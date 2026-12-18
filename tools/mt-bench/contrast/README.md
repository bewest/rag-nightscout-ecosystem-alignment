# Contrast harness

Record of the single-site contrast campaign: N stock single-site processes behind one nginx, driven with the
same probes as the multitenant compose baseline (`../compose-baseline/probes/fanout.js` via its `RESTART_CMD`
option). Generated secrets and site plans stay in the private work directory (`NS_CON_WORK`) and are never
committed. Not run by any make target or gate; run by hand with `campaign.sh` / `contrast.sh` (environment at
the top of `contrast.sh`).
