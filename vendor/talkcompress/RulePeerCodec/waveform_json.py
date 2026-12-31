"""JSON-safe waveform transport using the existing CCCC stream primitives.

No new compression algorithm, CCZ frame, browser worker or audio player.
Named parts and canonical waveform receipt are the existing TalkCompress
representation. The outer object is transport metadata/base64 only.
"""
from __future__ import annotations

import base64
import binascii
import io
import re
from functools import lru_cache

from shared import load_vendored
from .numeric_rows import _read_numeric_receipt, _rotation_digest, _ROTATION_RECEIPT_MAX
from .snapshot_delta import packet_json
from .waveform import (_MAX_BYTES, _MAX_SOURCE, _SCHEMA as _WAVE_SCHEMA,
                       pack_waveform, unpack_waveform, unpack_waveform_range)

_SCHEMA = 'talkcompress-waveform-json/1'
_PACK_OPTIONS = {'period_frames','sample_width','channels','sample_rate','signed'}
_RESTORE_OPTIONS = {'start','stop','verify_source','expected_source_sha256'}


@lru_cache(maxsize=1)
def _cccc():
    """Use the existing exact pinned CCCC copy; never an implicit installed module."""
    return load_vendored('talkcompress_waveform_cccc','vendor/makimonolib/_cacherecycle.py')


def _options(value, keys):
    if value is None:
        return {}
    if type(value) is not dict or not set(value)<=keys:
        raise ValueError('unexpected waveform JSON options')
    return value


def _b64(raw):
    return base64.b64encode(raw).decode('ascii')


def _decode(text, limit):
    if type(text) is not str or len(text)>4*((limit+2)//3):
        raise ValueError('base64 waveform part exceeds limit')
    try:
        raw=base64.b64decode(text,validate=True)
    except (ValueError,binascii.Error) as error:
        raise ValueError('invalid waveform base64') from error
    if len(raw)>limit or _b64(raw)!=text:
        raise ValueError('noncanonical or oversized waveform base64')
    return raw


def _hash(value):
    return type(value) is str and re.fullmatch(r'[0-9a-f]{64}',value) is not None


def _size(record):
    return len(packet_json(record).encode('utf-8'))


def _object(raw):
    out=io.BytesIO()
    writer=_cccc().DeflateWriter(out,max_bytes=_MAX_BYTES)
    writer.write(raw)
    result=writer.finish()
    compressed=out.getvalue()
    if result['bytes']!=len(raw) or result['sha256']!=_rotation_digest(raw):
        raise ValueError('CCCC deflate receipt differs from source')
    def record(encoding, body):
        return {'encoding':encoding,'bytes':len(raw),'stored_bytes':len(body),
                'stored_sha256':_rotation_digest(body),'b64':_b64(body)}
    plain,packed=record('raw',raw),record('deflate',compressed)
    # Compare the complete JSON/base64 object, not only compressed bytes.
    return packed if _size(packed)<_size(plain) else plain


def _storage(parts,receipt):
    roles,objects={},{}
    for role,raw in parts.items():
        digest=_rotation_digest(raw)
        roles[role]=digest
        if digest not in objects:
            objects[digest]=_object(raw)
    return {'schema':_SCHEMA,'receipt_b64':_b64(receipt),'parts':roles,'objects':objects}


def _measure(parts,*,receipt):
    # The existing measured-storage hook requires a separate raw receipt
    # length. Here total is the actual compact JSON transport size, including
    # base64-expanded receipt and objects; the remaining bytes are the
    # non-raw-receipt measured transport cost, not a CCZ disk-size claim.
    total=_size(_storage(parts,receipt))
    return {'ccz_bytes':total-len(receipt),'receipt_bytes':len(receipt),'total_bytes':total}


def _restore_objects(storage, *, expected_source_sha256=None):
    if (type(storage) is not dict or set(storage)!={'schema','receipt_b64','parts','objects'}
            or storage['schema']!=_SCHEMA or type(storage['parts']) is not dict
            or type(storage['objects']) is not dict or not 1<=len(storage['parts'])<=8
            or not 1<=len(storage['objects'])<=8):
        raise ValueError('invalid waveform JSON transport')
    receipt=_decode(storage['receipt_b64'],_ROTATION_RECEIPT_MAX)
    doc=_read_numeric_receipt(receipt)
    roles,objects=storage['parts'],storage['objects']
    if (doc.get('schema')!=_WAVE_SCHEMA or doc.get('parts')!=roles
            or any(type(k) is not str or not k or not _hash(v) for k,v in roles.items())
            or set(objects)!=set(roles.values()) or not _hash(doc.get('sha256'))):
        raise ValueError('waveform transport roles differ from receipt')
    if expected_source_sha256 is not None and (not _hash(expected_source_sha256) or expected_source_sha256!=doc['sha256']):
        raise ValueError('waveform source identity differs from expected asset')
    decoded={}
    logical=stored=0
    for digest,obj in objects.items():
        if (type(obj) is not dict or set(obj)!={'encoding','bytes','stored_bytes','stored_sha256','b64'}
                or obj['encoding'] not in ('raw','deflate') or not _hash(obj['stored_sha256'])
                or type(obj['bytes']) is not int or not 0<=obj['bytes']<=_MAX_BYTES
                or type(obj['stored_bytes']) is not int or not 0<=obj['stored_bytes']<=_MAX_BYTES):
            raise ValueError('invalid waveform transport object')
        logical+=obj['bytes'];stored+=obj['stored_bytes']
        if logical+len(receipt)>_MAX_BYTES or stored+len(receipt)>_MAX_BYTES:
            raise ValueError('waveform transport exceeds total size')
        body=_decode(obj['b64'],obj['stored_bytes'])
        if len(body)!=obj['stored_bytes'] or _rotation_digest(body)!=obj['stored_sha256']:
            raise ValueError('stored waveform object integrity mismatch')
        if obj['encoding']=='raw':
            raw=body
        else:
            out=io.BytesIO()
            _cccc().inflate_verified(io.BytesIO(body),out,size=obj['bytes'],sha256=digest)
            raw=out.getvalue()
        if len(raw)!=obj['bytes'] or _rotation_digest(raw)!=digest:
            raise ValueError('restored waveform object integrity mismatch')
        decoded[digest]=raw
    if sum(len(decoded[digest]) for digest in roles.values())>_MAX_BYTES:
        raise ValueError('logical waveform parts exceed size')
    return {role:decoded[digest] for role,digest in roles.items()},receipt,doc


def pack_waveform_json(raw_b64, options=None):
    """JSON-safe two-argument bridge for the existing PythonRoom invoke_json.

    Returned storage is opaque to the browser; stored_bytes is canonical
    compact JSON UTF-8 size including base64/receipt/metadata. Identity
    competes at that same storage cost. No voice recipe or cache-key policy.
    """
    raw=_decode(raw_b64,_MAX_SOURCE)
    result=pack_waveform(raw,**_options(options,_PACK_OPTIONS),measure=_measure)
    chosen=result['selected']
    storage=_storage(chosen['parts'],chosen['receipt'])
    stored_bytes=_size(storage)
    if stored_bytes!=chosen['total_bytes']:
        raise ValueError('waveform transport measurement changed')
    parts,receipt,_=_restore_objects(storage)
    if unpack_waveform(parts,receipt)!=raw:
        raise ValueError('waveform transport roundtrip mismatch')
    return {'storage':storage,'stored_bytes':stored_bytes,
            'identity_stored_bytes':result['identity_total_bytes'],
            'source_sha256':result['source_sha256'],'source_bytes':len(raw),
            'meta':result['meta'],'method':chosen['method']}


def restore_waveform_json(storage, options=None):
    """Full original raw_b64 by default, or selected frame PCM pcm_b64.

    Explicit start/stop keys choose a frame range. The caller can bind the
    expected original SHA independently of the receipt. Compressed objects
    still require complete verified inflation, so long voice tracks should
    use the caller's existing bounded phrase/segment asset units.
    """
    options=_options(options,_RESTORE_OPTIONS)
    parts,receipt,doc=_restore_objects(storage, expected_source_sha256=options.get('expected_source_sha256'))
    verify=options.get('verify_source',False)
    if type(verify) is not bool:
        raise ValueError('verify_source must be bool')
    if 'start' not in options and 'stop' not in options:
        raw=unpack_waveform(parts,receipt)
        return {'raw_b64':_b64(raw),'source_sha256':doc['sha256'],
                'source_sha256_verified':True,'encoded_sha256_verified':True,'meta':doc['meta']}
    result=unpack_waveform_range(parts,receipt,start=options.get('start',0),
                                 stop=options.get('stop'),verify_source=verify)
    return {'pcm_b64':_b64(result.pop('pcm')),**result}
