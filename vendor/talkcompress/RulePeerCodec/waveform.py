"""Lossless frame-aligned PCM/WAV adapter over existing predictive rows.

Only explicitly declared sample periods are predictors. No audio synthesis,
frequency detection, resampling, or conversion of spatial wavelength to time.
Python's wave module owns WAV parsing; all original header/trailer bytes stay
unchanged. Unknown formats and unhelpful candidates retain original bytes.
"""
from __future__ import annotations

import io
import json
import re
import struct
import sys
import wave

from .numeric_rows import (MAX_COLUMNS, MAX_VALUES, _ROTATION_SCHEMA, _ROTATION_RECEIPT_MAX,
    _integer_row_shape, _checked_row_range, _measured_parts_storage,
    _read_numeric_receipt, _rotation_digest, pack_integer_rows, unpack_integer_rows)
from .predictive_rows import (MAX_PREDICTOR_VALUES, SCHEMA as _PREDICTIVE_SCHEMA,
    pack_predictive_rows, unpack_predictive_rows_range)
from .snapshot_delta import packet_json

_SCHEMA = 'talkcompress-waveform/1'
_MAX_BYTES = 16 * 1024 * 1024
_MAX_SOURCE = _MAX_BYTES - _ROTATION_RECEIPT_MAX
_META = {'format','sample_width','channels','sample_rate','signed','frames','period_frames'}


def _metadata(fmt, width=None, channels=None, rate=None, signed=None, frames=None, period=None):
    if period is not None and (type(period) is not int or not 1 <= period <= MAX_PREDICTOR_VALUES):
        raise ValueError('period_frames must be a bounded positive integer')
    if fmt == 'opaque':
        if any(v is not None for v in (width,channels,rate,signed,frames)):
            raise ValueError('opaque data has no observed PCM metadata')
    elif (fmt not in ('wav','pcm') or type(width) is not int or width not in (1,2,3,4)
            or type(channels) is not int or not 1 <= channels <= MAX_COLUMNS
            or (rate is not None and (type(rate) is not int or not 1 <= rate <= 0xffffffff))
            or type(signed) is not bool or type(frames) is not int or frames < 0
            or frames*channels*width > _MAX_BYTES
            or (fmt == 'wav' and (rate is None or signed != (width != 1)))):
        raise ValueError('invalid PCM metadata')
    return dict(zip(('format','sample_width','channels','sample_rate','signed','frames','period_frames'),
                    (fmt,width,channels,rate,signed,frames,period),strict=True))


def _wav(raw, period, *, interval=None):
    try:
        stream=io.BytesIO(raw)
        with wave.open(stream,'rb') as source:
            # The stdlib opens at the data payload. Verify the observed byte
            # span exactly; never search for a possibly duplicated PCM pattern.
            offset=stream.tell()
            width, channels, count, rate = source.getsampwidth(), source.getnchannels(), source.getnframes(), source.getframerate()
            meta = _metadata('wav',width,channels,rate,width!=1,count,period)
            stride=channels*width
            if interval is None:
                # One extra requested frame detects malformed partial frame bytes
                # hidden by the integer frame count, but does not include RIFF pad.
                payload=source.readframes(count+1)
                expected=count*stride
            else:
                # The source bytes must already have a verified whole digest.
                # Seek to the final frame and check its exact length/remainder
                # without allocating the entire decoded PCM timeline.
                tail=max(0,count-1)
                source.setpos(tail)
                if len(source.readframes(count-tail+1))!=(count-tail)*stride:
                    raise ValueError('incomplete final PCM frame')
                a,b=_checked_row_range(count,*interval)
                source.setpos(a)
                payload=source.readframes(b-a)
                expected=(b-a)*stride
                offset+=a*stride
            if source.getcomptype() != 'NONE' or len(payload) != expected:
                raise ValueError('incomplete PCM frames')
    except (wave.Error,EOFError,ValueError,OverflowError,RuntimeError,IndexError,struct.error):
        return _metadata('opaque',period=period), None, None
    # The stdlib wave reader returns native-endian multibyte samples. Prove
    # any endian conversion against the actual little-endian byte span; an
    # unknown mismatch fails closed, never claiming an exact PCM range.
    span=raw[offset:offset+len(payload)]
    if span!=payload:
        if (sys.byteorder=='big' and width>1
                and span==b''.join(payload[i:i+width][::-1] for i in range(0,len(payload),width))):
            payload=span
        else:
            return _metadata('opaque',period=period),None,None
    return meta,payload,offset


def _format(raw, period, width, channels, rate, signed):
    if width is None and channels is None and rate is None and signed is None:
        return _wav(raw,period)
    if type(width) is not int or type(channels) is not int or width not in (1,2,3,4) or not 1 <= channels <= MAX_COLUMNS:
        raise ValueError('explicit PCM requires sample_width and channels')
    stride=width*channels
    if len(raw)%stride:
        raise ValueError('raw PCM ends inside a frame')
    return _metadata('pcm',width,channels,rate,width!=1 if signed is None else signed,len(raw)//stride,period),raw,0


def _rows(pcm, meta):
    width, channels, signed = meta['sample_width'],meta['channels'],meta['signed']
    view=memoryview(pcm); stride=width*channels
    return ([int.from_bytes(view[i+j:i+j+width],'little',signed=signed) for j in range(0,stride,width)]
            for i in range(0,len(view),stride))


def _pcm(packet, meta):
    columns,rows=unpack_integer_rows(packet)
    if columns!=meta['channels']:
        raise ValueError('PCM channel count differs from numeric packet')
    try:
        return b''.join(v.to_bytes(meta['sample_width'],'little',signed=meta['signed']) for row in rows for v in row)
    except OverflowError as error:
        raise ValueError('decoded sample outside declared PCM range') from error


def _receipt(raw, method, parts, meta, numeric=None):
    return packet_json({'schema':_SCHEMA,'method':method,'bytes':len(raw),'sha256':_rotation_digest(raw),
                        'parts':{k:_rotation_digest(v) for k,v in parts.items()},'meta':meta,'numeric':numeric}).encode()


def _validate(parts, receipt):
    doc=_read_numeric_receipt(receipt)
    if (set(doc)!={'schema','method','bytes','sha256','parts','meta','numeric'} or doc['schema']!=_SCHEMA
            or doc['method'] not in ('identity','prediction') or type(doc['bytes']) is not int
            or not 0<=doc['bytes']<=_MAX_SOURCE or type(doc['sha256']) is not str or not re.fullmatch(r'[0-9a-f]{64}',doc['sha256'])
            or type(parts) is not dict or type(doc['parts']) is not dict or set(parts)!=set(doc['parts'])
            or any(type(v) is not bytes for v in parts.values()) or sum(map(len,parts.values()))>_MAX_BYTES
            or any(_rotation_digest(v)!=doc['parts'][k] for k,v in parts.items())
            or type(doc['meta']) is not dict or set(doc['meta'])!=_META):
        raise ValueError('invalid waveform receipt or packet digest')
    m=doc['meta'];_metadata(m['format'],m['sample_width'],m['channels'],m['sample_rate'],m['signed'],m['frames'],m['period_frames'])
    if doc['method']=='identity':
        if set(parts)!={'source'} or doc['numeric'] is not None:
            raise ValueError('invalid waveform identity parts')
    else:
        if m['format'] not in ('pcm','wav') or type(doc['numeric']) is not dict or m['period_frames'] is None:
            raise ValueError('invalid numeric waveform metadata')
        numeric=doc['numeric']
        if (numeric.get('rows')!=m['frames'] or numeric.get('columns')!=m['channels']
                or m['frames']*m['channels']>MAX_VALUES or m['period_frames']*m['channels']>MAX_PREDICTOR_VALUES):
            raise ValueError('invalid waveform numeric shape')
        if numeric.get('schema')==_PREDICTIVE_SCHEMA:
            if (numeric.get('kind')!='integer' or numeric.get('method') not in ('dense-residual','sparse-residual')
                    or numeric.get('phase_stride')!=(1 if m['period_frames']>1 else 0)
                    or 'predictor' not in parts):
                raise ValueError('invalid waveform phase predictor')
            period,width,_=_integer_row_shape(parts['predictor'])
            if (period,width)!=(m['period_frames'],m['channels']):
                raise ValueError('declared waveform period differs from predictor')
        elif numeric.get('schema')!=_ROTATION_SCHEMA:
            raise ValueError('unexpected waveform numeric receipt schema')
        framing={'prefix','suffix'} if m['format']=='wav' else set()
        if not framing<=set(parts) or (m['format']=='pcm' and set(parts)&{'prefix','suffix'}):
            raise ValueError('invalid waveform framing')
        if sum(len(parts[k]) for k in framing)+m['frames']*m['channels']*m['sample_width']!=doc['bytes']:
            raise ValueError('waveform frame length differs from source size')
    return doc


def _identity(parts,doc,*,interval=None):
    raw=parts['source'];m=doc['meta']
    if len(raw)!=doc['bytes'] or _rotation_digest(raw)!=doc['sha256']:
        raise ValueError('waveform source integrity mismatch')
    if m['format']=='wav':
        observed,pcm,_=_wav(raw,m['period_frames'],interval=interval)
        if observed!=m:raise ValueError('WAV metadata differs from source')
    elif m['format']=='pcm':
        if len(raw)!=m['frames']*m['channels']*m['sample_width']:
            raise ValueError('PCM metadata differs from source')
        stride=m['sample_width']*m['channels']
        pcm=raw if interval is None else raw[interval[0]*stride:interval[1]*stride]
    else:
        pcm=None
    return raw,pcm


def _predicted(parts,doc,start,stop):
    numeric={k:v for k,v in parts.items() if k not in ('prefix','suffix')}
    result=unpack_predictive_rows_range(numeric,packet_json(doc['numeric']).encode(),start=start,stop=stop)
    return _pcm(result['packet'],doc['meta'])


def _whole(parts,doc):
    if doc['method']=='identity':return _identity(parts,doc)
    m=doc['meta'];pcm=_predicted(parts,doc,0,m['frames'])
    raw=parts.get('prefix',b'')+pcm+parts.get('suffix',b'')
    if len(raw)!=doc['bytes'] or _rotation_digest(raw)!=doc['sha256']:
        raise ValueError('waveform source integrity mismatch')
    if m['format']=='wav':
        observed,decoded,_=_wav(raw,m['period_frames'])
        if observed!=m or decoded!=pcm:raise ValueError('WAV restored framing mismatch')
    return raw,pcm


def unpack_waveform(parts,receipt):
    """Restore and verify exact original WAV/PCM/opaque bytes."""
    return _whole(parts,_validate(parts,receipt))[0]


def unpack_waveform_range(parts,receipt,*,start=0,stop=None,verify_source=False):
    """Restore interleaved PCM bytes for [start,stop) frames, not a WAV file.

    Prediction ranges use existing indexed numeric residual restoration. All
    encoded parts are verified; complete original SHA is not claimed for a
    partial predicted range unless requested. Identity starts with the whole
    raw object, so its full SHA is verified; WAV seeks directly to requested frames.
    """
    doc=_validate(parts,receipt);m=doc['meta']
    if type(verify_source) is not bool or m['format']=='opaque':
        raise ValueError('PCM range unavailable or invalid verification flag')
    start,stop=_checked_row_range(m['frames'],start,stop);stride=m['sample_width']*m['channels']
    full=verify_source or doc['method']=='identity' or (start,stop)==(0,m['frames'])
    if doc['method']=='identity':
        _,pcm=_identity(parts,doc,interval=(start,stop))
    elif full:
        _,pcm=_whole(parts,doc);pcm=pcm[start*stride:stop*stride]
    else:
        pcm=_predicted(parts,doc,start,stop)
    if len(pcm)!=(stop-start)*stride:raise ValueError('PCM range length mismatch')
    return {'pcm':pcm,'start':start,'stop':stop,'frames':m['frames'],'channels':m['channels'],
            'sample_width':m['sample_width'],'sample_rate':m['sample_rate'],'signed':m['signed'],
            'source_sha256':doc['sha256'],'slice_sha256':_rotation_digest(pcm),
            'source_sha256_verified':full,'encoded_sha256_verified':True}


def pack_waveform(raw,*,period_frames=None,sample_width=None,channels=None,sample_rate=None,signed=None,measure=None):
    """Choose raw identity or exact periodic PCM prediction by complete cost.

    With no PCM arguments, stdlib wave discovers supported WAV; other data
    remains opaque. Explicit raw PCM is interleaved little-endian integer
    frames. A declared period in sample frames is not spatial wavelength.
    Without a usable period or measured saving, retain exact original bytes.
    """
    if type(raw) is not bytes or len(raw)>_MAX_SOURCE or (measure is not None and not callable(measure)):
        raise ValueError('expected bounded waveform bytes and optional storage measure')
    if period_frames is not None and (type(period_frames) is not int or not 1<=period_frames<=MAX_PREDICTOR_VALUES):
        raise ValueError('invalid declared period')
    meta,pcm,offset=_format(raw,period_frames,sample_width,channels,sample_rate,signed)
    candidates=[]
    def consider(method,parts,receipt):
        if unpack_waveform(parts,receipt)!=raw:raise ValueError('waveform candidate mismatch')
        raw_size=sum(map(len,parts.values()))+len(receipt)
        total=raw_size if measure is None else _measured_parts_storage(parts,receipt,measure)[2]
        candidates.append({'method':method,'total_bytes':total,'raw_total_bytes':raw_size})
        return {**candidates[-1],'parts':parts,'receipt':receipt}
    parts={'source':raw};best=consider('identity',parts,_receipt(raw,'identity',parts,meta));baseline=best['total_bytes']
    p=period_frames;c=meta['channels'];n=meta['frames']
    if (offset is not None and p is not None and n is not None and n>p
            and n*c<=MAX_VALUES and p*c<=MAX_PREDICTOR_VALUES
            # Worst case: an eight-byte residual per value (or up to
            # 500k index/correction pairs), bounded table, framing, receipt.
            and len(raw)-len(pcm)+max(n*c*8,min(n*c,MAX_VALUES//2)*16)+p*c*8
                +_ROTATION_RECEIPT_MAX+64<=_MAX_BYTES):
        frame_bytes=c*meta['sample_width'];source=pack_integer_rows(_rows(pcm,meta),columns=c)
        predictor=pack_integer_rows(_rows(pcm[:p*frame_bytes],meta),columns=c)
        framing={'prefix':raw[:offset],'suffix':raw[offset+len(pcm):]} if meta['format']=='wav' else {}
        def measured(parts,*,receipt):return measure({**parts,**framing},receipt=receipt)
        chosen=pack_predictive_rows(source,predictor=predictor,phase_stride=1 if p>1 else 0,
                                    measure=None if measure is None else measured)['selected']
        parts={**chosen['parts'],**framing};receipt=_receipt(raw,'prediction',parts,meta,json.loads(chosen['receipt']))
        if sum(map(len,parts.values()))<=_MAX_BYTES:
            candidate=consider('prediction',parts,receipt)
            if candidate['total_bytes']<best['total_bytes']:best=candidate
    return {'source_sha256':_rotation_digest(raw),'source_bytes':len(raw),'meta':meta,
            'identity_total_bytes':baseline,'saving_vs_identity':baseline-best['total_bytes'],
            'selected':best,'candidates':candidates}
