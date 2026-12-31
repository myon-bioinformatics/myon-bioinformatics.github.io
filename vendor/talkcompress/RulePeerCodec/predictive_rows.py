"""Exact residual selection over existing numerical packets.

A caller supplies an integer rotation seed or a serialized integer/binary64
phase predictor table. The predictor never performs floating-point arithmetic on
restore. Integer residuals are signed differences; binary64 residuals are XOR
of stored words. Dense/sparse use TNB1 and complete measured storage cost.
"""
from array import array
from itertools import islice
import re
import struct

from .numeric_rows import (MAX_VALUES, _ROTATION_SCHEMA, _shape, _bit_row_shape,
    _iter_bit_values, _minimum_signed_bits, _rotation_digest, _rotation_generator,
    _integer_row_shape, _numeric_row_shape, _numeric_rows_slice, _rotation_seed, _rotating_range,
    _checked_row_range, _range_restore, _restore_rotation_range,
    _read_numeric_receipt, _measured_parts_storage,
    pack_integer_rows, unpack_integer_rows, pack_numeric_rows, unpack_numeric_rows,
    pack_rotation_rows, unpack_rotation_rows)
from .snapshot_delta import packet_json

SCHEMA = 'talkcompress-predictive-rows/1'
MAX_PREDICTOR_VALUES = 4096
_MAX_PACKET = 14 + 8 * MAX_VALUES
_KEYS = {'schema', 'kind', 'method', 'rows', 'columns', 'permutation', 'modulus',
         'phases', 'phase_stride', 'source_sha256', 'part_sha256'}


def _bits(value):
    return struct.unpack('>Q', struct.pack('>d', value))[0]


def _value(bits):
    return struct.unpack('>d', struct.pack('>Q', bits))[0]


def _source(packet):
    if type(packet) is not bytes or len(packet) > _MAX_PACKET:
        raise ValueError('invalid source packet size')
    if packet.startswith(b'TNI1'):
        kind, unpack, pack = 'integer', unpack_integer_rows, pack_integer_rows
    elif packet.startswith(b'TNR1'):
        kind, unpack, pack = 'binary64', unpack_numeric_rows, pack_numeric_rows
    else:
        raise ValueError('expected canonical TNI1 or TNR1 source')
    columns, rows = unpack(packet)
    if pack(rows, columns=columns) != packet:
        raise ValueError('source packet must be canonical')
    return kind, columns, rows


def _predictor(packet, kind, columns, count, permutation, modulus, phases, phase_stride,
               *, start=0, stop=None):
    start, stop = _checked_row_range(count, start, stop)
    if type(packet) is not bytes or len(packet) > 14 + 8 * MAX_PREDICTOR_VALUES:
        raise ValueError('predictor exceeds bound')
    if kind == 'integer' and phase_stride is None:
        inverse, modulus, phases = _rotation_generator(columns, permutation, modulus, phases)
        seed = _rotation_seed(packet, columns, modulus)
        return _rotating_range(seed, inverse, modulus, phases, start, stop)
    if any(v is not None for v in (permutation, modulus, phases)):
        raise ValueError('phase table does not use a permutation or modular phases')
    if kind == 'integer':
        period, width, _ = _integer_row_shape(packet)
    else:
        period, width = _numeric_row_shape(packet)
    if (width != columns or not period or period * columns > MAX_PREDICTOR_VALUES
            or type(phase_stride) is not int or not 0 <= phase_stride < period):
        raise ValueError('invalid phase table shape or stride')
    if kind == 'integer':
        _, words = unpack_integer_rows(packet)
    else:
        _, table = unpack_numeric_rows(packet)
        words = [[_bits(v) for v in row] for row in table]
    return (words[(t * phase_stride) % period] for t in range(start, stop))


def _receipt(kind, method, parts, source, rows, columns, permutation=None, modulus=None,
             phases=None, phase_stride=None):
    return packet_json({'schema': SCHEMA, 'kind': kind, 'method': method, 'rows': rows,
                        'columns': columns, 'permutation': permutation, 'modulus': modulus,
                        'phases': phases, 'phase_stride': phase_stride,
                        'source_sha256': _rotation_digest(source),
                        'part_sha256': {k: _rotation_digest(v) for k, v in parts.items()}}).encode()


def _restore_prediction_range(parts, receipt, start, stop):
    data = _read_numeric_receipt(receipt)
    if type(parts) is not dict:
        raise ValueError('expected packet parts')
    if data.get('schema') == _ROTATION_SCHEMA:
        if set(parts) != {'coefficients'}:
            raise ValueError('unexpected rotation packet parts')
        return _restore_rotation_range(parts['coefficients'], receipt, start, stop)
    if (set(data) != _KEYS or data['schema'] != SCHEMA or data['kind'] not in ('integer', 'binary64')
            or data['method'] not in ('identity', 'dense-residual', 'sparse-residual')
            or type(data['source_sha256']) is not str or not re.fullmatch(r'[0-9a-f]{64}', data['source_sha256'])
            or type(data['part_sha256']) is not dict or set(data['part_sha256']) != set(parts)
            or any(type(v) is not bytes or len(v) > _MAX_PACKET or _rotation_digest(v) != data['part_sha256'][k]
                   for k,v in parts.items())):
        raise ValueError('invalid prediction receipt or packet identity')
    kind, method, columns, count = data['kind'], data['method'], data['columns'], data['rows']
    _shape(count, columns)
    start, stop = _checked_row_range(count, start, stop)
    gen = (data['permutation'], data['modulus'], data['phases'], data['phase_stride'])
    if method == 'identity':
        if kind != 'binary64' or any(v is not None for v in gen) or set(parts) != {'source'}:
            raise ValueError('invalid identity predictor')
        size, width, rows = _numeric_rows_slice(parts['source'], start, stop)
        if (width, size) != (columns, count):
            raise ValueError('identity source shape mismatch')
        source = pack_numeric_rows(rows, columns=columns)
    else:
        if set(parts) != {'predictor', 'residual'}:
            raise ValueError('unexpected residual packet parts')
        predicted = _predictor(parts['predictor'], kind, columns, count, *gen, start=start, stop=stop)
        packet = parts['residual']
        nr, nc, bits, signed = _bit_row_shape(packet)
        if signed != (kind == 'integer'):
            raise ValueError('residual signedness mismatch')
        first, last = start*columns, stop*columns
        if method == 'dense-residual':
            if (nr, nc) != (count, columns):
                raise ValueError('dense residual shape mismatch')
            deltas = _iter_bit_values(packet, last-first, bits, signed, offset=first)
        else:
            if nc != 2 or nr > count * columns:
                raise ValueError('sparse residual shape mismatch')
            residual = _iter_bit_values(packet, nr*nc, bits, signed)

            def dense():
                # Scan every encoded sparse pair for canonical order/domain,
                # but generate zeros/coordinates only in the requested range.
                previous, cursor = -1, first
                for position, correction in zip(residual, residual, strict=True):
                    if not previous < position < count * columns:
                        raise ValueError('sparse residual indices must be sorted and unique')
                    if correction == 0:
                        raise ValueError('sparse zero correction')
                    previous = position
                    if first <= position < last:
                        for _ in range(cursor, position):
                            yield 0
                        yield correction
                        cursor = position + 1
                for _ in range(cursor, last):
                    yield 0
            deltas = dense()

        def restored():
            for row in predicted:
                correction = islice(deltas, columns)
                if kind == 'integer':
                    yield [v+d for v,d in zip(row, correction, strict=True)]
                else:
                    yield [_value(v^d) for v,d in zip(row, correction, strict=True)]
            if next(deltas, None) is not None:
                raise ValueError('trailing residual')
        pack = pack_integer_rows if kind == 'integer' else pack_numeric_rows
        source = pack(restored(), columns=columns)
    return source, data, start, stop


def unpack_predictive_rows_range(parts, receipt, *, start=0, stop=None, verify_source=False):
    """Restore [start,stop) source rows with encoded-part SHA checks.

    Predictor/dense residual access uses selected indices only; sparse
    residual order/domain is checked across all encoded corrections.
    A partial range does not verify the whole source SHA unless requested
    (which explicitly restores all rows); full range always verifies it.
    Compressed CCZ still needs its own storage-reader/inflate step.
    """
    return _range_restore(lambda a,b: _restore_prediction_range(parts, receipt, a,b),
                          receipt, start, stop, verify_source=verify_source)


def unpack_predictive_rows(parts, receipt):
    """Recover complete exact source bytes and check the whole source SHA."""
    return unpack_predictive_rows_range(parts, receipt)['packet']


def pack_predictive_rows(source, *, predictor, permutation=None, modulus=None, phases=None,
                         phase_stride=None, measure=None):
    """Compare existing identity/exact rotation vs exact predictor+residual pair.

    `source` is canonical signed TNI1 or finite TNR1. For integers supply an
    existing one-row integer predictor and explicit permutation/optional
    destination phases, or a TNI1 phase table and explicit stride. Binary64
    uses a finite TNR1 table. Table stride is in 0..period-1. The selected packet parts and canonical JSON
    receipt are returned separately; decoder only uses integer arithmetic
    and exact IEEE bit XOR/interpretation. No implicit predictor inference.
    """
    if measure is not None and not callable(measure):
        raise ValueError('expected storage measurement callable')
    kind, columns, matrix = _source(source)
    count = len(matrix)
    gen = (permutation, modulus, phases, phase_stride)
    predicted = _predictor(predictor, kind, columns, count, *gen)
    candidates, best = [], None

    def consider(method, parts, receipt):
        nonlocal best
        if unpack_predictive_rows(parts, receipt) != source:
            raise ValueError('prediction candidate roundtrip mismatch')
        raw = sum(map(len, parts.values()))
        overhead = len(receipt)
        stored, total = raw, raw+overhead
        if measure is not None:
            stored, overhead, total = _measured_parts_storage(parts, receipt, measure)
        row = {'method': method, 'packet_bytes': raw, 'receipt_bytes': overhead,
               'raw_total_bytes': raw+overhead, 'storage_bytes': stored, 'total_bytes': total}
        candidates.append(row)
        if best is None or total < best['total_bytes']:
            best = {**row, 'parts': parts, 'receipt': receipt}

    if kind == 'integer':
        # A phase table has no column permutation: use the existing ordinary
        # rows/constant-row baseline, not a second identity codec.
        rotation = permutation if phase_stride is None else list(range(columns))
        exact = pack_rotation_rows(matrix, columns=columns, permutation=rotation,
                                   modulus=modulus, phases=phases, measure=measure)['selected']
        parts = {'coefficients': exact['packet']}
        if unpack_predictive_rows(parts, exact['receipt']) != source:
            raise ValueError('rotation baseline roundtrip mismatch')
        row = {k: exact[k] for k in ('method', 'packet_bytes', 'receipt_bytes', 'raw_total_bytes',
                                    'storage_bytes', 'total_bytes')}
        candidates.append(row)
        best = {**row, 'parts': parts, 'receipt': exact['receipt']}
    else:
        parts = {'source': source}
        consider('identity', parts, _receipt(kind, 'identity', parts, source, count, columns))
    baseline = best['total_bytes']
    residuals = array('q' if kind == 'integer' else 'Q')
    unavailable = None
    for row, guess in zip(matrix, predicted, strict=True):
        for v,p in zip(row, guess, strict=True):
            d = v-p if kind == 'integer' else _bits(v)^p
            if kind == 'integer' and not -(1 << 63) <= d < (1 << 63):
                unavailable = 'signed-int64-residual-overflow'
                break
            residuals.append(d)
        if unavailable:
            break
    if unavailable is None and count:
        signed = kind == 'integer'
        width = _minimum_signed_bits(residuals) if signed else max(1,max((v.bit_length() for v in residuals),default=1))
        dense = (list(residuals[i:i+columns]) for i in range(0, len(residuals), columns))
        parts = {'predictor': predictor, 'residual': pack_integer_rows(dense, columns=columns, bits=width, signed=signed)}
        consider('dense-residual', parts, _receipt(kind, 'dense-residual', parts, source, count, columns, *gen))
        nonzero = sum(bool(v) for v in residuals)
        if nonzero <= MAX_VALUES//2:
            index_width = (len(residuals)-1).bit_length() + int(signed)
            sparse = ([i,v] for i,v in enumerate(residuals) if v)
            parts = {'predictor': predictor, 'residual': pack_integer_rows(sparse, columns=2,
                     bits=max(width,index_width), signed=signed)}
            consider('sparse-residual', parts, _receipt(kind, 'sparse-residual', parts, source, count, columns, *gen))
    return {'source_bytes': len(source), 'source_sha256': _rotation_digest(source),
            'baseline_total_bytes': baseline, 'saving_vs_baseline': baseline-best['total_bytes'],
            'raw_complete_smaller_than_source': best['raw_total_bytes'] < len(source),
            'cost': 'raw' if measure is None else 'caller-measured',
            'residual_unavailable': unavailable, 'selected': best, 'candidates': candidates}
