%% jjk_build_model.m  -- builds jjk_wpvsc.slx (test harness + operator panel)
% Run from the folder containing jjk_controller.m, jjk_plant.m, jjk_scenario.m
clear; clc; bdclose all;
mdl = 'jjk_wpvsc';
new_system(mdl); open_system(mdl);
set_param(mdl,'SolverType','Fixed-step','Solver','FixedStepDiscrete', ...
    'FixedStep','0.01','StopTime','100','EnablePacing','off');

% ---- MATLAB Function blocks (code is loaded from the .m files)
addEM(mdl,'Scenario',  'jjk_scenario',   [160  40 330 270],  3, 12);
addEM(mdl,'Controller','jjk_controller', [560  40 760 400], 13,  5);
addEM(mdl,'Plant',     'jjk_plant',      [980  40 1180 360], 9,  9);

% ---- support blocks
add_block('simulink/Sources/Clock',    [mdl '/Clock'], 'Position',[40 60 70 80]);
add_block('simulink/Sources/Constant', [mdl '/tc'], 'Value','3', 'Position',[40 180 90 210]);
udn = {'UD_fref','UD_run','UD_state'};
for i = 1:3
    add_block('simulink/Discrete/Unit Delay',[mdl '/' udn{i}], ...
        'InitialCondition','0','SampleTime','0.01', ...
        'Position',[820 60+60*i 860 90+60*i]);
end
add_block('simulink/Signal Routing/Mux',[mdl '/LogMux'],'Inputs','13', ...
    'Position',[1300 40 1310 400]);
add_block('simulink/Sinks/To Workspace',[mdl '/Log'],'VariableName','logdata', ...
    'SaveFormat','Array','Decimation','10','SampleTime','-1', ...
    'Position',[1360 200 1440 240]);

% ---- operator inputs (used when tc = 0): constants -> OpMux -> Scenario input 3
opn  = {'Op_Start','Op_Stop','Op_Reset','Op_Auto','Op_Setpoint','Op_ManualFreq', ...
        'Op_Valve','Inj_Sensor','Inj_Comms','Inj_DryRun','Inj_Estop','Inj_DriveTrip'};
opv  = {'0','0','0','1','2.5','44','0.8','0','0','0','0','0'};
add_block('simulink/Signal Routing/Mux',[mdl '/OpMux'],'Inputs','12','Position',[200 520 205 960]);
for i = 1:12
    y = 520 + 36*(i-1);
    add_block('simulink/Sources/Constant',[mdl '/' opn{i}],'Value',opv{i}, ...
        'Position',[40 y 150 y+26]);
    add_line(mdl,[opn{i} '/1'],['OpMux/' num2str(i)],'autorouting','smart');
end

% ---- wiring helper:  c(src, srcPort, dst, dstPort)
c = @(s,sp,d,dp) add_line(mdl,[s '/' num2str(sp)],[d '/' num2str(dp)],'autorouting','smart');

c('Clock',1,'Scenario',1);  c('tc',1,'Scenario',2);  c('OpMux',1,'Scenario',3);
for i = 1:7, c('Plant',i,'Controller',i); end
for i = 1:6, c('Scenario',i,'Controller',7+i); end
c('Controller',1,'UD_fref',1);  c('UD_fref',1,'Plant',1);
c('Controller',2,'UD_run',1);   c('UD_run',1,'Plant',2);
c('Controller',3,'UD_state',1); c('UD_state',1,'Plant',3);
for i = 1:6, c('Scenario',6+i,'Plant',3+i); end
c('Clock',1,'LogMux',1);      c('Plant',8,'LogMux',2);   c('Controller',5,'LogMux',3);
c('Controller',1,'LogMux',4); c('Plant',6,'LogMux',5);   c('Plant',5,'LogMux',6);
c('Plant',9,'LogMux',7);      c('Controller',3,'LogMux',8); c('Controller',4,'LogMux',9);
c('Scenario',5,'LogMux',10);  c('Scenario',7,'LogMux',11); c('Scenario',4,'LogMux',12);
c('Controller',2,'LogMux',13);
add_line(mdl,'LogMux/1','Log/1','autorouting','smart');

% ---- operator displays (standard blocks, work live in paced simulation)
add_block('simulink/Signal Routing/Mux',[mdl '/MuxP'],'Inputs','2','Position',[1000 520 1005 560]);
add_block('simulink/Signal Routing/Mux',[mdl '/MuxF'],'Inputs','2','Position',[1000 600 1005 640]);
add_block('simulink/Sinks/Scope',[mdl '/Trends'],'NumInputPorts','3','Position',[1100 520 1160 660]);
c('Scenario',5,'MuxP',1);   c('Controller',5,'MuxP',2);       % setpoint, measured pressure
c('Controller',1,'MuxF',1); c('Plant',6,'MuxF',2);            % command, feedback frequency
c('MuxP',1,'Trends',1);     c('MuxF',1,'Trends',2);           c('Plant',5,'Trends',3);
disp_list = {'STATE','Controller',3; 'ALARM_WORD','Controller',4; 'PRESSURE_bar','Controller',5; ...
             'FREQ_Hz','Plant',6; 'CURRENT_A_simulated','Plant',5};
for i = 1:size(disp_list,1)
    nm = disp_list{i,1};
    add_block('simulink/Sinks/Display',[mdl '/' nm],'Position',[1250 520+60*(i-1) 1330 550+60*(i-1)], ...
        'ShowName','on');
    c(disp_list{i,2},disp_list{i,3},nm,1);
end
% legend: STATE 0 Stopped, 1 Ready, 2 Starting, 3 RunMan, 4 RunAuto, 5 Stopping, 6 Fault
%         ALARM_WORD bits: A01=1 A02=2 A03=4 A04=8 A05=16 A06=32 A07=64

% ---- dashboard controls (library simulink_hmi_blocks; bound to the Op_/Inj_ constants)
ctl = { 'Knob',          'Op_Setpoint',   [260 520 340 600], [2.0 -1 2.8]; ...
        'Slider',        'Op_ManualFreq', [260 620 400 660], [30 -1 50]; ...
        'Slider',        'Op_Valve',      [260 680 400 720], [0 -1 1.2]; ...
        'Rocker Switch', 'Op_Auto',       [420 520 470 600], []; ...
        'Push Button',   'Op_Start',      [500 520 580 560], []; ...
        'Push Button',   'Op_Stop',       [500 580 580 620], []; ...
        'Push Button',   'Op_Reset',      [500 640 580 680], []; ...
        'Rocker Switch', 'Inj_Sensor',    [420 640 470 720], []; ...
        'Rocker Switch', 'Inj_Comms',     [600 520 650 600], []; ...
        'Rocker Switch', 'Inj_DryRun',    [600 640 650 720], []; ...
        'Rocker Switch', 'Inj_Estop',     [680 520 730 600], []; ...
        'Rocker Switch', 'Inj_DriveTrip', [680 640 730 720], [] };
manual = {};
for i = 1:size(ctl,1)
    blk = [mdl '/Ctl_' ctl{i,2}];
    cands = {ctl{i,1}};
    if strcmp(ctl{i,1},'Rocker Switch'), cands = {'Rocker Switch','Toggle Switch','Slider Switch'}; end
    added = false;
    for k = 1:numel(cands)
        try
            add_block(['simulink_hmi_blocks/' cands{k}],blk,'Position',ctl{i,3});
            added = true; break
        catch ME
            lastMsg = ME.message;
        end
    end
    if ~added
        manual{end+1} = [ctl{i,2} ' (could not add: ' lastMsg ')']; continue
    end
    if ~isempty(ctl{i,4}), try, set_param(blk,'Limits',ctl{i,4}); catch, end, end
    try
        b = Simulink.HMI.ParamSourceInfo;
        b.BlockPath = Simulink.BlockPath([mdl '/' ctl{i,2}]);
        b.ParamName = 'Value';
        set_param(blk,'Binding',b);
    catch ME
        manual{end+1} = [ctl{i,2} ' (bind by hand: ' ME.message ')'];
    end
end

save_system(mdl);
disp('Model built: jjk_wpvsc.slx');
if isempty(manual)
    disp('All dashboard controls bound. Next: run jjk_open_panel');
else
    disp('Bind these dashboard controls by hand (select control, click the block, Connect):');
    cellfun(@(s) disp(['  - ' s]), manual);
end

function addEM(mdl,name,fname,pos,nIn,nOut)
blk = [mdl '/' name];
add_block('simulink/User-Defined Functions/MATLAB Function',blk,'Position',pos);
rt = sfroot;
ch = rt.find('-isa','Stateflow.EMChart','Path',blk);
ch.Script = fileread([fname '.m']);
ph = get_param(blk,'PortHandles');
if numel(ph.Inport) ~= nIn || numel(ph.Outport) ~= nOut
    error(['Ports of ' name ' not created (' num2str(numel(ph.Inport)) ' in, ' ...
        num2str(numel(ph.Outport)) ' out, expected ' num2str(nIn) '/' num2str(nOut) ...
        '). Check the function signature in ' fname '.m']);
end
end
