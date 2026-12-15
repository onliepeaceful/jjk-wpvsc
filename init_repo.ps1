# Creates the Git history in logical commits. Run from the repository root (Windows PowerShell):
#   powershell -ExecutionPolicy Bypass -File scripts\init_repo.ps1
# Commit dates are the date you run this script. Your own git identity is used as author.
$ErrorActionPreference = 'Stop'
if (-not (git config user.name) -or -not (git config user.email)) {
  Write-Host 'Set your git identity first:'
  Write-Host '  git config --global user.name "Your Name"'
  Write-Host '  git config --global user.email "you@example.com"'
  exit 1
}
if (Test-Path .git) { Write-Host 'A git repository already exists here. Nothing done.'; exit 1 }
git init -b main | Out-Null

function Commit($message, $paths) {
  $existing = @($paths | Where-Object { Test-Path $_ })
  if ($existing.Count -eq 0) { Write-Host "skipped (nothing to add): $message"; return }
  git add -- $existing
  git diff --cached --quiet
  if ($LASTEXITCODE -ne 0) { git commit -q -m $message; Write-Host "committed: $message" }
}

Commit 'Add README, gitignore, repository layout and setup scripts' @('README.md', '.gitignore', 'results/README.md', 'results/.gitkeep', 'scripts/init_repo.ps1', 'scripts/init_repo.sh')
Commit 'Add simulated plant: drive ramp, motor lag, pump curve, pressure node and sensor' @('simulink/jjk_plant.m')
Commit 'Add controller: state machine, PI loop, alarms A01-A07 and anti-cycling' @('simulink/jjk_controller.m')
Commit 'Add test scenarios TC-01 to TC-14 and interactive operator-panel mode' @('simulink/jjk_scenario.m')
Commit 'Add Simulink model builder, test runner and panel launcher' @('simulink/jjk_build_model.m', 'simulink/jjk_run_tests.m', 'simulink/jjk_open_panel.m')
Commit 'Add data layer: SQLite ingest, automatic checks and report generator' @('hmi/common.py', 'hmi/verify.py', 'hmi/ingest.py', 'hmi/report.py', 'hmi/requirements.txt', 'hmi/README.md')
Commit 'Add HMI API and dashboard with role-based access and alarm workflow' @('hmi/app.py', 'hmi/static/index.html')
Commit 'Add role-based access test script and saved evidence' @('hmi/test_roles.py', 'docs/evidence/role_test_results.md', 'docs/evidence/role_test_results.csv')
Commit 'Add simulation results for TC-01 to TC-14' @('results')
Commit 'Add project summary and engineering design dossier Parts A to C' @('docs/JJK-WPVSC_Project_Summary.docx', 'docs/JJK-WPVSC_Dossier_Part_A_ERD_EDB_RAC_RTM.docx', 'docs/JJK-WPVSC_Dossier_Part_B_FDS_IOD_CDS_ICD_MDS_PDS.docx', 'docs/JJK-WPVSC_Dossier_Part_C_VVP_FAT_defects_ITP_SAT_COM.docx')
Commit 'Add evidence screenshots of the dashboard and Simulink panel' @('docs/evidence/dashboard_tc01_normal_run.png', 'docs/evidence/dashboard_tc09_estop.png', 'docs/evidence/simulink_model_trends_tc14.png', 'docs/evidence/simulink_panel_interactive_tc0.png', 'docs/evidence/simulink_model_tc0.png')

git tag -a v0.1-simulation-mvp -m 'Simulation MVP: 54 of 54 checks and 25 of 25 role checks passed'
Write-Host ''
git log --oneline
Write-Host ''
Write-Host 'Done. To publish: create an empty repository on your Git host, then run:'
Write-Host '  git remote add origin <repository-url>'
Write-Host '  git push -u origin main --tags'
