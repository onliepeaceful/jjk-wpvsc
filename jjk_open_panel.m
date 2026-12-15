%% jjk_open_panel.m  -- run the model interactively as an operator panel
% Real-time paced. Press START, flip AUTO/manual, turn the setpoint knob,
% change the demand valve, inject faults. Stop the simulation with the Stop button.
mdl = 'jjk_wpvsc';
load_system(mdl); open_system(mdl);
set_param([mdl '/tc'],'Value','0');                 % tc = 0: operator panel drives the scenario inputs
set_param(mdl,'EnablePacing','on','PacingRate','1','StopTime','inf');
set_param(mdl,'SimulationCommand','start');
disp('Running in real time. Open the Trends scope and use the dashboard controls.');
disp('Run jjk_run_tests afterwards: it switches pacing off and restores the test cases.');
