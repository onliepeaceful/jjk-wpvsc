#!/usr/bin/env bash
# Creates the Git history in logical commits. Run from the repository root:  bash scripts/init_repo.sh
# Commit dates are the date you run this script. Your own git identity is used as author.
set -e
if [ -z "$(git config user.name)" ] || [ -z "$(git config user.email)" ]; then
  echo 'Set your git identity first:'
  echo '  git config --global user.name "Your Name"'
  echo '  git config --global user.email "you@example.com"'
  exit 1
fi
if [ -d .git ]; then echo 'A git repository already exists here. Nothing done.'; exit 1; fi
git init -b main >/dev/null

commit() {
  msg="$1"; shift
  existing=()
  for p in "$@"; do [ -e "$p" ] && existing+=("$p"); done
  if [ ${#existing[@]} -eq 0 ]; then echo "skipped (nothing to add): $msg"; return; fi
  git add -- "${existing[@]}"
  if ! git diff --cached --quiet; then git commit -q -m "$msg"; echo "committed: $msg"; fi
}

commit 'Add README, gitignore, repository layout and setup scripts' README.md .gitignore results/README.md results/.gitkeep scripts/init_repo.ps1 scripts/init_repo.sh
commit 'Add simulated plant: drive ramp, motor lag, pump curve, pressure node and sensor' simulink/jjk_plant.m
commit 'Add controller: state machine, PI loop, alarms A01-A07 and anti-cycling' simulink/jjk_controller.m
commit 'Add test scenarios TC-01 to TC-14 and interactive operator-panel mode' simulink/jjk_scenario.m
commit 'Add Simulink model builder, test runner and panel launcher' simulink/jjk_build_model.m simulink/jjk_run_tests.m simulink/jjk_open_panel.m
commit 'Add data layer: SQLite ingest, automatic checks and report generator' hmi/common.py hmi/verify.py hmi/ingest.py hmi/report.py hmi/requirements.txt hmi/README.md
commit 'Add HMI API and dashboard with role-based access and alarm workflow' hmi/app.py hmi/static/index.html
commit 'Add role-based access test script and saved evidence' hmi/test_roles.py docs/evidence/role_test_results.md docs/evidence/role_test_results.csv
commit 'Add simulation results for TC-01 to TC-14' results
commit 'Add project summary and engineering design dossier Parts A to C' docs/JJK-WPVSC_Project_Summary.docx docs/JJK-WPVSC_Dossier_Part_A_ERD_EDB_RAC_RTM.docx docs/JJK-WPVSC_Dossier_Part_B_FDS_IOD_CDS_ICD_MDS_PDS.docx docs/JJK-WPVSC_Dossier_Part_C_VVP_FAT_defects_ITP_SAT_COM.docx
commit 'Add evidence screenshots of the dashboard and Simulink panel' docs/evidence/dashboard_tc01_normal_run.png docs/evidence/dashboard_tc09_estop.png docs/evidence/simulink_model_trends_tc14.png docs/evidence/simulink_panel_interactive_tc0.png docs/evidence/simulink_model_tc0.png

git tag -a v0.1-simulation-mvp -m 'Simulation MVP: 54 of 54 checks and 25 of 25 role checks passed'
echo; git log --oneline; echo
echo 'Done. To publish: create an empty repository on your Git host, then run:'
echo '  git remote add origin <repository-url>'
echo '  git push -u origin main --tags'
