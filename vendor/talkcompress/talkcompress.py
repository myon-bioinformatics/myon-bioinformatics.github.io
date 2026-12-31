#!/usr/bin/env python3
"""TalkCompress public entry point.

Text: existing DensityFacadeRoute layers (not a promise of losslessness).
Grammar, snapshot, pack-json and session: exact reversible transport and its evaluation.
All algorithms remain in their owning modules; no extra runtime dependency.
Snapshot byte-mode requires only this file and RulePeerCodec/snapshot_delta.py
at the same pinned checkout. Other operations need their existing modules/data.
"""
from __future__ import annotations

import argparse
import sys

from RulePeerCodec.snapshot_delta import (
    MAX_PACKET_BYTES,
    MAX_REPLAY_PACKETS,
    MAX_SNAPSHOT_BYTES,
    apply_update,
    make_update,
    replay_updates,
    snapshot_bytes,
    update_candidates,
)

__all__ = [
    "MAX_PACKET_BYTES", "MAX_REPLAY_PACKETS", "MAX_SNAPSHOT_BYTES", "snapshot_bytes",
    "make_update", "apply_update", "update_candidates", "replay_updates",
    "encode_grammar", "decode_grammar", "json_dictionary_candidates",
    "measure_snapshot_session", "measure_snapshot_matrix",
    "estimate_tokens", "load_counter", "pack_json", "unpack_json",
    "pack_numeric_rows", "unpack_numeric_rows",
    "pack_integer_rows", "unpack_integer_rows", "select_integer_transform",
    "pack_rotation_rows", "unpack_rotation_rows", "unpack_rotation_rows_range",
    "pack_rotation_bank", "unpack_rotation_bank",
    "pack_toon_rotation", "unpack_toon_rotation",
    "pack_waveform", "unpack_waveform", "unpack_waveform_range",
    "pack_waveform_json", "restore_waveform_json",
    "pack_predictive_rows", "unpack_predictive_rows", "unpack_predictive_rows_range",
    "pack_modular_power_rows", "unpack_modular_power_rows",
    "pack_numeric_dictionary_rows", "unpack_numeric_dictionary_rows", "main",
]


def encode_grammar(data, grammar, *, codec=None, packer=None):
    """Byte-exact grammar encoding; explicit CCCC/SSIS backends when needed."""
    from talklib.compare_spell_alphabets import encode
    return encode(data, grammar, codec=codec, packer=packer)


def decode_grammar(text, grammar, *, codec=None, packer=None):
    """Restore the exact original bytes with the same grammar."""
    from talklib.compare_spell_alphabets import decode
    return decode(text, grammar, codec=codec, packer=packer)


def json_dictionary_candidates(training, *, max_bytes=None):
    """Discover frozen JSON lexeme dictionaries from explicit training bytes."""
    from RulePeerCodec.json_lexicon import session_candidates
    if max_bytes is None:
        from talklib.compare_spell_alphabets import MAX_BYTES
        max_bytes = MAX_BYTES
    return session_candidates(training, max_bytes=max_bytes)


def measure_snapshot_session(snapshots, *, tokenizer=None, tokenizer_name=None,
                             lexicon=False, training=None):
    """Existing session evaluation; no inference or implicit tokenizer."""
    from talklib.snapshot_session import evaluate
    return evaluate(snapshots, tokenizer=tokenizer, tokenizer_name=tokenizer_name,
                    lexicon=lexicon, training=training)


def measure_snapshot_matrix(snapshots, *, lexicon=False, training=None):
    """Existing o200k_base, cl100k_base and Qwen3 measurement matrix."""
    from talklib.snapshot_session import evaluate_matrix
    return evaluate_matrix(snapshots, lexicon=lexicon, training=training)


def pack_json(raw, *, require_zlib_saving=False, fine_grained=False):
    """Return the measured self-contained JSON packet only if it saves bytes."""
    from RulePeerCodec.json_packet import pack_json as pack
    return pack(raw, require_zlib_saving=require_zlib_saving, fine_grained=fine_grained)


def unpack_json(packet):
    """Restore a self-contained JSON packet with exact hash verification."""
    from RulePeerCodec.json_packet import unpack_json as unpack
    return unpack(packet)


def pack_numeric_rows(rows, *, columns):
    """Lossless binary64 rows; shape only, no domain semantics."""
    from RulePeerCodec.numeric_rows import pack_numeric_rows as pack
    return pack(rows, columns=columns)


def unpack_numeric_rows(packet):
    """Return (columns, rows) from the bounded binary representation."""
    from RulePeerCodec.numeric_rows import unpack_numeric_rows as unpack
    return unpack(packet)


def pack_integer_rows(rows, *, columns, bits=None, signed=True):
    from RulePeerCodec.numeric_rows import pack_integer_rows as pack
    return pack(rows, columns=columns, bits=bits, signed=signed)


def unpack_integer_rows(packet):
    from RulePeerCodec.numeric_rows import unpack_integer_rows as unpack
    return unpack(packet)


def pack_modular_power_rows(rows, *, columns, exponent_first, exponent_count):
    """Return an exact finite-family seed packet, or None for ordinary rows."""
    from RulePeerCodec.numeric_rows import pack_modular_power_rows as pack
    return pack(rows, columns=columns, exponent_first=exponent_first,
                exponent_count=exponent_count)


def unpack_modular_power_rows(packet, *, exponent_first, exponent_count):
    """Expand an unsigned byte seed row with explicit exponents."""
    from RulePeerCodec.numeric_rows import unpack_modular_power_rows as unpack
    return unpack(packet, exponent_first=exponent_first, exponent_count=exponent_count)


def pack_rotation_rows(rows, *, columns, permutation, modulus=None, phases=None, measure=None):
    """Compare exact declared rotation regeneration to ordinary integer rows."""
    from RulePeerCodec.numeric_rows import pack_rotation_rows as pack
    return pack(rows, columns=columns, permutation=permutation, modulus=modulus,
                phases=phases, measure=measure)


def unpack_rotation_rows(packet, receipt):
    """Verify the receipt and return exact canonical TNI1 source bytes."""
    from RulePeerCodec.numeric_rows import unpack_rotation_rows as unpack
    return unpack(packet, receipt)


def pack_rotation_bank(roles, *, cycle, columns, permutation, modulus=None, phases=None, measure=None):
    """Compare a single explicit transaction's rotated numeric role bank."""
    from RulePeerCodec.rotation_bank import pack_rotation_bank as pack
    return pack(roles, cycle=cycle, columns=columns, permutation=permutation,
                modulus=modulus, phases=phases, measure=measure)


def unpack_rotation_bank(parts, receipt, *, roles=None, phase=None, row_range=None):
    """Restore all or selected role/phase TNI1 bytes, with verified optional slices."""
    from RulePeerCodec.rotation_bank import unpack_rotation_bank as unpack
    return unpack(parts, receipt, roles=roles, phase=phase, row_range=row_range)


def unpack_rotation_rows_range(packet, receipt, *, start=0, stop=None, verify_source=False):
    from RulePeerCodec.numeric_rows import unpack_rotation_rows_range as unpack
    return unpack(packet, receipt, start=start, stop=stop, verify_source=verify_source)


def pack_toon_rotation(raw, *, path, permutation, modulus=None, phases=None, measure=None):
    from RulePeerCodec.toon_rotation import pack_toon_rotation as pack
    return pack(raw, path=path, permutation=permutation, modulus=modulus,
                phases=phases, measure=measure)


def unpack_toon_rotation(parts, receipt):
    from RulePeerCodec.toon_rotation import unpack_toon_rotation as unpack
    return unpack(parts, receipt)


def pack_waveform(raw, *, period_frames=None, sample_width=None, channels=None, sample_rate=None, signed=None, measure=None):
    from RulePeerCodec.waveform import pack_waveform as pack
    return pack(raw, period_frames=period_frames, sample_width=sample_width,
                channels=channels, sample_rate=sample_rate, signed=signed, measure=measure)


def unpack_waveform(parts, receipt):
    from RulePeerCodec.waveform import unpack_waveform as unpack
    return unpack(parts, receipt)


def unpack_waveform_range(parts, receipt, *, start=0, stop=None, verify_source=False):
    from RulePeerCodec.waveform import unpack_waveform_range as unpack
    return unpack(parts, receipt, start=start, stop=stop, verify_source=verify_source)


def pack_waveform_json(raw_b64, options=None):
    from RulePeerCodec.waveform_json import pack_waveform_json as pack
    return pack(raw_b64, options)


def restore_waveform_json(storage, options=None):
    from RulePeerCodec.waveform_json import restore_waveform_json as restore
    return restore(storage, options)


def pack_predictive_rows(source, *, predictor, permutation=None, modulus=None, phases=None,
                         phase_stride=None, measure=None):
    from RulePeerCodec.predictive_rows import pack_predictive_rows as pack
    return pack(source, predictor=predictor, permutation=permutation, modulus=modulus,
                phases=phases, phase_stride=phase_stride, measure=measure)


def unpack_predictive_rows(parts, receipt):
    from RulePeerCodec.predictive_rows import unpack_predictive_rows as unpack
    return unpack(parts, receipt)


def unpack_predictive_rows_range(parts, receipt, *, start=0, stop=None, verify_source=False):
    from RulePeerCodec.predictive_rows import unpack_predictive_rows_range as unpack
    return unpack(parts, receipt, start=start, stop=stop, verify_source=verify_source)


def select_integer_transform(values, *, transforms, measure, receipt_for):
    """Compare exact integer representations with caller-supplied transforms and storage."""
    from RulePeerCodec.numeric_rows import select_integer_transform as select
    return select(values, transforms=transforms, measure=measure, receipt_for=receipt_for)


def pack_numeric_dictionary_rows(rows, *, columns):
    from RulePeerCodec.numeric_rows import pack_numeric_dictionary_rows as pack
    return pack(rows, columns=columns)


def unpack_numeric_dictionary_rows(dictionary, indices):
    from RulePeerCodec.numeric_rows import unpack_numeric_dictionary_rows as unpack
    return unpack(dictionary, indices)


def estimate_tokens(text):
    """Heuristic only; never substitute this for a real tokenizer measurement."""
    from TokenCostHeuristic.token_cost_heuristic import estimate_tokens as estimate
    return estimate(text)


def load_counter(name, *, exact_wire=True):
    """Return (real token counter or None, unavailability reason)."""
    from talklib.tokenizer import load_counter as load
    return load(name, exact_wire=exact_wire)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     epilog="Use COMMAND --help for its existing options.")
    parser.add_argument("command", choices=("text", "snapshot", "pack-json", "grammar", "session",
                                            "experiment", "compare"),
                        help="text: layers; snapshot/pack-json/grammar: lossless; others: evaluation")
    args = list(sys.argv[1:] if argv is None else argv)
    command = parser.parse_args(args[:1]).command
    if command == "snapshot":
        from RulePeerCodec.snapshot_delta import main as snapshot_main
        return snapshot_main(args[1:])
    if command == "pack-json":
        from RulePeerCodec.json_packet import main as packet_main
        return packet_main(args[1:])
    if command == "text":
        from DensityFacadeRoute.density_facade_route import main as text_main
        return text_main(args[1:])
    from talklib.compare_spell_alphabets import main as experiment_main
    return experiment_main(args)


if __name__ == "__main__":
    raise SystemExit(main())
