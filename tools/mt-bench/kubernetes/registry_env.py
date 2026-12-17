"""The private image registry (host and namespace) comes from one environment variable, never from a file in Git.

NS_QUAL_REGISTRY is the registry host and namespace, for example `registry.digitalocean.com/<namespace>`. Case files, campaign
bases and the prepull template write `${NS_QUAL_REGISTRY}/nightscout-mt-qualification@sha256:...`; the digests stay pinned in Git.
`expand` is applied where a file is read (case_file.read, the launcher's prepull template), so a case that names the variable
with the variable unset or malformed refuses with NS_QUAL_REGISTRY_UNSET before any provider or cluster action.
"""
import os
import re

VARIABLE = 'NS_QUAL_REGISTRY'
TOKEN = '${' + VARIABLE + '}'
IMAGE = 'nightscout-mt-qualification'
# The namespace (last path segment) names the pull secret that docker login created in the cluster: `registry-${NS_QUAL_REGISTRY_NAMESPACE}`.
NAMESPACE_TOKEN = '${' + VARIABLE + '_NAMESPACE}'


class RegistryUnset(ValueError):
    pass


def value(environ=None):
    found = (os.environ if environ is None else environ).get(VARIABLE, '')
    if not re.fullmatch(r'[a-z0-9.-]+(:[0-9]+)?(/[A-Za-z0-9._-]+)+', found):
        raise RegistryUnset(VARIABLE + '_UNSET')
    return found


def expand(text, environ=None):
    """The text with every ${NS_QUAL_REGISTRY} replaced; unchanged (and no variable needed); ${NS_QUAL_REGISTRY_NAMESPACE} is its last path segment when it names none."""
    if TOKEN in text or NAMESPACE_TOKEN in text:
        registry = value(environ)
        text = text.replace(TOKEN, registry).replace(NAMESPACE_TOKEN, registry.rsplit('/', 1)[1])
    return text


def controller_prefix(environ=None):
    return value(environ) + '/' + IMAGE + '@'
