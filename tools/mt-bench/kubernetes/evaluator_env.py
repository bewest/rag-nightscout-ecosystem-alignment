"""Evaluator and api binding inputs for a bulk-fixture render, taken from a campaign manifest.

The builder's evaluators must run with the settings the campaign gives its cases, or catch-up after a
bulk load measures a different evaluator. campaign.py reads them from manifest
standard.caseDefaults.binding (Standard.run); this reads the same place. The roleEnv is copied from the
manifest, never written here. Resident limit and evaluator memory are left to the deploy binding's own
model (connection-budget.libsonnet: residentMax from the owned count per slice, memory request =
baseMiB + perResidentMiB x residentMax), so inputs carry no NS_EVALUATOR_RESIDENT_MAX and no
evaluatorMemory, and the evaluator resource override names no memory. The one way a case sets the resident limit is
the case file's `evaluator.residentMax` (C5(8) density experiments), appended by case_file.build_manifest after these
rows; the campaign roleEnv itself still may not name it."""
import copy
import json
from pathlib import Path


class Mismatch(ValueError):
    pass


def campaign_binding(manifest):
    """standard.caseDefaults.binding of a campaign manifest (a path or a parsed document)."""
    if not isinstance(manifest, dict):
        manifest = json.loads(Path(manifest).read_bytes())
    binding = (manifest.get('standard') or {}).get('caseDefaults', {}).get('binding')
    if not isinstance(binding, dict) or not binding.get('roleEnv'):
        raise Mismatch('campaign manifest has no standard.caseDefaults.binding.roleEnv')
    return binding


def role_env(manifest):
    env = copy.deepcopy(campaign_binding(manifest)['roleEnv'])
    # Only the evaluator must carry settings; the api role may have none (the resident window switch it carried is gone).
    if not env.get('evaluator'):
        raise Mismatch('campaign roleEnv names no evaluator settings')
    for role, entries in env.items():
        if any(e.get('name') == 'NS_EVALUATOR_RESIDENT_MAX' for e in entries):
            raise Mismatch('campaign roleEnv sets NS_EVALUATOR_RESIDENT_MAX for %s; the binding sizes it' % role)
    return env


def evaluator_resources(cpu, ephemeral='16Mi'):
    """Evaluator request override without memory: memory is the binding's model."""
    return {'requests': {'cpu': cpu, 'ephemeral-storage': ephemeral}}


def binding_inputs(manifest):
    """Inputs the builder's render adds: the campaign roleEnv only (no evaluatorMemory, no resident limit)."""
    return {'roleEnv': role_env(manifest)}
