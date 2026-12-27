"""SSIS-owned numerical-gradient verification for any prepared vacuum model.

This checks the analytic gradients produced by the SSIS force field against
independent central differences of the *full report's* energy, instead of
trusting the optimizer-facing objective's shared force kernel. It neither
minimizes a structure nor estimates any force-field parameters.
"""
import math


def _finite(value, name, *, positive=False, nonnegative=False):
    if type(value) not in (int, float):
        raise ValueError(f"{name} must be a finite number")
    try:
        value = float(value)
    except OverflowError as error:
        raise ValueError(f"{name} must be a finite number") from error
    if not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number")
    if positive and value <= 0 or nonnegative and value < 0:
        raise ValueError(f"{name} is out of range")
    return value


def _verification_coordinates(problem, coordinates_nm):
    source = problem.initial_coordinates_nm if coordinates_nm is None else coordinates_nm
    if type(source) not in (list, tuple) or not 1 <= len(source) <= 768:
        raise ValueError("expected 1..768 flat Cartesian coordinates")
    if len(source) % 3:
        raise ValueError("coordinate count must be divisible by three")
    coords = tuple(_finite(v, f"coordinates_nm[{i}]") for i, v in enumerate(source))
    return coords


def verify_vacuum_gradient(problem, coordinates_nm=None, *, step_nm=1e-6,
                           abs_tol=2e-4, rel_tol=1e-5, indices=None):
    """Verify selected flat Cartesian derivatives for a prepared SSIS model.

    `problem` is created by `prepare_vacuum`; inputs and outputs use nm
    and kJ/mol. No coordinates are modified in place. If `indices` is None,
    check every xyz component (up to 768 for a 256-atom problem). Explicit
    indices are zero-based *flat coordinate indices*, not atom identifiers.
    Out-of-domain perturbations are rejected, never silently skipped.
    `passed=False` is returned for a finite but wrong derivative; invalid
    inputs and singular perturbed structures raise ValueError.
    """
    h = _finite(step_nm, "step_nm", positive=True)
    if not 1e-10 <= h <= 1e-2:
        raise ValueError("step_nm must be within [1e-10, 1e-2]")
    atol = _finite(abs_tol, "abs_tol", nonnegative=True)
    rtol = _finite(rel_tol, "rel_tol", nonnegative=True)
    coords = _verification_coordinates(problem, coordinates_nm)
    if indices is None:
        selected = tuple(range(len(coords)))
    else:
        if type(indices) not in (list, tuple) or not indices:
            raise ValueError("indices must be a nonempty list or tuple")
        if any(type(i) is not int or not 0 <= i < len(coords) for i in indices):
            raise ValueError("indices contain invalid coordinate indices")
        if len(set(indices)) != len(indices):
            raise ValueError("duplicate coordinate index")
        selected = tuple(indices)
    energy, gradient = problem.objective(coords)
    if type(gradient) not in (list, tuple) or len(gradient) != len(coords):
        raise ValueError("analytic gradient length does not match positions")
    analytic = tuple(_finite(v, f"analytic[{i}]") for i, v in enumerate(gradient))
    energy = _finite(energy, "energy")
    report = problem.evaluate_at(coords)
    if not isinstance(report, dict) or not isinstance(report.get("energy_kj_mol"), dict):
        raise ValueError("missing independent full SSIS energy report")
    report_energy = _finite(report["energy_kj_mol"].get("total"), "full report energy")
    if not math.isclose(energy, report_energy, rel_tol=1e-12, abs_tol=1e-12):
        raise ValueError("objective energy differs from full SSIS report")
    measured = []
    passed = True
    for index in selected:
        low, high = list(coords), list(coords)
        low[index] -= h
        high[index] += h
        minus = _finite(problem.evaluate_at(low)["energy_kj_mol"]["total"],
                        f"energy_minus[{index}]")
        plus = _finite(problem.evaluate_at(high)["energy_kj_mol"]["total"],
                       f"energy_plus[{index}]")
        numerical = (plus-minus)/(2*h)
        if not math.isfinite(numerical):
            raise ValueError("nonfinite numerical gradient")
        difference = abs(numerical-analytic[index])
        threshold = atol+rtol*max(abs(numerical), abs(analytic[index]))
        ok = difference <= threshold
        passed = passed and ok
        measured.append({
            "index": index,
            "analytic_kj_mol_nm": analytic[index],
            "numerical_kj_mol_nm": numerical,
            "absolute_error_kj_mol_nm": difference,
            "threshold_kj_mol_nm": threshold,
            "passed": ok,
        })
    return {
        "schema": "vacuum-gradient-verification/1",
        "passed": passed,
        "coordinates_checked": len(selected),
        "atom_count": len(coords)//3,
        "step_nm": h,
        "abs_tol_kj_mol_nm": atol,
        "rel_tol": rtol,
        "maximum_absolute_error_kj_mol_nm": max(row["absolute_error_kj_mol_nm"]
                                                 for row in measured),
        "results": measured,
    }


def verify_vacuum_structure(structure, parameters, *, model=None, coordinates_nm=None,
                            step_nm=1e-6, abs_tol=2e-4, rel_tol=1e-5, indices=None):
    """Prepare and check a physical SSIS model in one call (no optimizer)."""
    from .vacuum_problem import prepare_vacuum
    problem = prepare_vacuum(structure, parameters, model=model)
    return verify_vacuum_gradient(problem, coordinates_nm, step_nm=step_nm,
                                  abs_tol=abs_tol, rel_tol=rel_tol, indices=indices)


def multibody_radial_reference(structure, parameters, *, model=None):
    """Independent scalar-radial oracle for an N-atom vacuum model.

    Sum *independent* closed-form two-site Coulomb/LJ interactions, along
    with harmonic bonds, for arbitrary atom counts and 1-2/1-3 exclusions.
    Angle/torsion/improper terms are rejected rather than silently ignored:
    those terms are verified with verify_vacuum_structure() instead.
    This is validation-only, not a second production force-field solver.
    """
    from itertools import combinations
    from .vacuum_model import _prepare_model
    from .vacuum_reference import isolated_pair_reference
    (selected, atoms, xyz, charges, sigmas, epsilons, bonds, exclusions,
     scales, angular) = _prepare_model(structure, parameters, model=model)
    if any(angular):
        raise ValueError("radial reference requires no angular terms")
    n = len(atoms)
    forces = [[0.0, 0.0, 0.0] for _ in range(n)]
    energies = {"bond": 0.0, "coulomb": 0.0, "lennard_jones": 0.0}
    def pair_geometry(i, j):
        displacement = tuple(x-y for x, y in zip(xyz[i], xyz[j]))
        r = math.sqrt(math.fsum(x*x for x in displacement))
        if r < 1e-6:
            raise ValueError("overlapping radial reference pair")
        return displacement, r
    def apply_pair_force(i, j, delta, radius, radial_derivative):
        for axis, component in enumerate(delta):
            change = -radial_derivative*component/radius
            forces[i][axis] += change
            forces[j][axis] -= change
    for (i, j), (r0, stiffness) in sorted(bonds.items()):
        delta, radius = pair_geometry(i, j)
        stretch = radius-r0
        energies["bond"] += 0.5*stiffness*stretch**2
        apply_pair_force(i, j, delta, radius, stiffness*stretch)
    pairs = 0
    for i, j in combinations(range(n), 2):
        if (i, j) in exclusions:
            continue
        delta, radius = pair_geometry(i, j)
        cscale, lscale = scales.get((i, j), (1.0, 1.0))
        site_pair = [
            {"charge_e": charges[k], "sigma_nm": sigmas[k],
             "epsilon_kj_mol": epsilons[k]} for k in (i, j)
        ]
        reference = isolated_pair_reference(radius, site_pair,
                                            coulomb_scale=cscale, lj_scale=lscale)
        energies["coulomb"] += reference["energy_kj_mol"]["coulomb"]
        energies["lennard_jones"] += reference["energy_kj_mol"]["lennard_jones"]
        apply_pair_force(i, j, delta, radius,
                         reference["denergy_dr_kj_mol_nm"])
        pairs += 1
    total = math.fsum(energies.values())
    if not math.isfinite(total) or not all(math.isfinite(v)
                                          for row in forces for v in row):
        raise ValueError("nonfinite radial reference")
    return {
        "schema": "vacuum-multibody-radial-reference/1",
        "model": selected,
        "atom_count": n,
        "nonbonded_pair_count": pairs,
        "excluded_pair_count": len(exclusions),
        "energy_kj_mol": {**energies, "total": total},
        "forces_kj_mol_nm": forces,
    }


def verify_vacuum_rigid_motion(problem, coordinates_nm=None, *,
                               energy_abs_tol=1e-8, force_abs_tol=1e-7, rel_tol=1e-10):
    """Check the physical symmetry of an isolated, prepared vacuum force field.

    Energy terms must be invariant under rigid translations and proper
    rotations; Cartesian forces must rotate covariantly. Use fixed, exact
    signed-axis permutations, not a second geometry solver or force field.
    The three transforms are probes, not a proof for all possible poses.
    Coordinates are nm, energy kJ/mol and forces kJ/(mol nm). External
    fields/restraints are not part of the SSIS vacuum model.
    """
    energy_atol = _finite(energy_abs_tol, "energy_abs_tol", nonnegative=True)
    force_atol = _finite(force_abs_tol, "force_abs_tol", nonnegative=True)
    rtol = _finite(rel_tol, "rel_tol", nonnegative=True)
    coords = _verification_coordinates(problem, coordinates_nm)
    points = tuple(coords[k:k+3] for k in range(0, len(coords), 3))

    def read_report(position):
        report = problem.evaluate_at(position)
        energy = report.get("energy_kj_mol")
        forces = report.get("forces_kj_mol_nm")
        if not isinstance(energy, dict) or "total" not in energy:
            raise ValueError("missing full SSIS energy terms")
        if (type(forces) not in (list, tuple) or len(forces) != len(points)
                or any(type(row) not in (tuple, list) or len(row) != 3 for row in forces)):
            raise ValueError("force vectors do not match coordinates")
        return ({key: _finite(value, key) for key, value in energy.items()},
                [tuple(_finite(value, "force") for value in row) for row in forces])

    def rotate(vector, axes):
        # Positive axis indices are one-based, negative indices flip the sign.
        return tuple(vector[axis-1] if axis > 0 else -vector[-axis-1] for axis in axes)

    before_energy, before_force = read_report(coords)
    cases = []
    for name, axes, offset in (
            ("translation", (1, 2, 3), (0.25, -0.5, 0.75)),
            ("rotation_z_90", (-2, 1, 3), (0.0, 0.0, 0.0)),
            ("cyclic_rotation_translation", (2, 3, 1), (-0.25, 0.5, 0.125))):
        moved = tuple(v + shift for point in points
                      for v, shift in zip(rotate(point, axes), offset, strict=True))
        after_energy, after_force = read_report(moved)
        if before_energy.keys() != after_energy.keys():
            raise ValueError("energy term set changed under rigid motion")
        energy_checks = [
            {"term": key, "expected_kj_mol": value, "observed_kj_mol": after_energy[key],
             "passed": math.isclose(value, after_energy[key], rel_tol=rtol, abs_tol=energy_atol)}
            for key, value in before_energy.items()
        ]
        force_checks = [
            {"atom_index": index, "axis": axis, "expected_kj_mol_nm": value,
             "observed_kj_mol_nm": observed,
             "passed": math.isclose(value, observed, rel_tol=rtol, abs_tol=force_atol)}
            for index, (original, actual) in enumerate(zip(before_force, after_force, strict=True))
            for axis, (value, observed) in enumerate(zip(rotate(original, axes), actual, strict=True))
        ]
        cases.append({"case": name, "signed_axes": list(axes), "translation_nm": list(offset),
                      "energy_checks": energy_checks, "force_checks": force_checks,
                      "passed": all(row["passed"] for row in energy_checks + force_checks)})
    return {"schema": "vacuum-rigid-motion-verification/1", "atom_count": len(points),
            "energy_abs_tol_kj_mol": energy_atol, "force_abs_tol_kj_mol_nm": force_atol,
            "rel_tol": rtol, "cases": cases,
            "passed": all(case["passed"] for case in cases)}
