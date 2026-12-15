%% jjk_run_tests.m  -- runs TC-01 ... TC-14, saves CSV + PNG evidence in /results
% SIMULATED plant: label all results as simulation, not physical performance.
mdl = 'jjk_wpvsc';
load_system(mdl);
set_param(mdl,'EnablePacing','off');       % tests run as fast as possible
tests = [1 2 3 4 5 51 52 6 7 8 9 10 11 12 13 14];
Tend  = [60 100 100 150 80 100 70 100 110 90 90 40 60 110 90 130];
names = {'t','p_true','p_meas','f_ref','f_fb','I_motor','Q','state', ...
         'alarm_word','sp','u_valve','mode_auto','run_req'};
if ~exist('results','dir'), mkdir('results'); end
stateName = {'STOPPED','READY','STARTING','RUN_MAN','RUN_AUTO','STOPPING','FAULT'};

for k = 1:numel(tests)
    set_param([mdl '/tc'],'Value',num2str(tests(k)));
    out = sim(mdl,'StopTime',num2str(Tend(k)));
    d = out.logdata;
    writetable(array2table(d,'VariableNames',names), ...
        sprintf('results/TC%02d.csv',tests(k)));

    seen = uint32(0);
    for v = unique(uint32(d(:,9)))', seen = bitor(seen,v); end
    fprintf('TC%02d: final state %s | alarm bits seen 0x%02X | max P %.2f bar\n', ...
        tests(k), stateName{d(end,8)+1}, double(seen), max(d(:,2)));

    f = figure('Visible','off','Position',[100 100 700 800]);
    subplot(4,1,1); plot(d(:,1),d(:,2),d(:,1),d(:,3),d(:,1),d(:,10),'--');
    ylabel('Pressure (bar)'); legend('true','measured','setpoint','Location','best');
    title(sprintf('TC-%02d (SIMULATED)',tests(k)));
    subplot(4,1,2); plot(d(:,1),d(:,4),d(:,1),d(:,5)); ylabel('Freq (Hz)');
    legend('command','feedback','Location','best');
    subplot(4,1,3); stairs(d(:,1),d(:,8)); ylabel('State'); ylim([-0.5 6.5]);
    subplot(4,1,4); stairs(d(:,1),d(:,9)); ylabel('Alarm word'); xlabel('Time (s)');
    exportgraphics(f,sprintf('results/TC%02d.png',tests(k)),'Resolution',120);
    close(f);
end
disp('Done. Results in the results folder.');
