# Case files and campaign bases name ${NS_QUAL_REGISTRY} (registry_env.py). The tests use a synthetic value; a test of the refusal removes it.
import os

os.environ.setdefault('NS_QUAL_REGISTRY', 'registry.example.invalid/lab')
