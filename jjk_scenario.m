function [cmd_start, cmd_stop, cmd_reset, mode_auto, sp, f_man, u_valve, inj_sensor, inj_comms, inj_dry, inj_estop, inj_trip] = jjk_scenario(t, tc, op)
% Test-case command and fault-injection profiles (TC-01 ... TC-10).
% tc: 1,2,3,4,5,51,52,6,7,8,9,10,11,12,13,14   (TC-05 has three variants: 5, 51, 52)
% inj_trip: 0 none, 1 drive fault bit, 2 motor overload (current only)
% tc = 0: interactive operator panel; op = [start stop reset auto sp f_man valve
%         inj_sensor inj_comms inj_dry inj_estop inj_trip] from the dashboard controls

cmd_start = 0; cmd_stop = 0; cmd_reset = 0; mode_auto = 1; sp = 2.5; f_man = 44; u_valve = 0.8;
inj_sensor = 0; inj_comms = 0; inj_dry = 0; inj_estop = 0; inj_trip = 0;

switch round(tc)
    case 0   % interactive operator panel
        cmd_start = op(1); cmd_stop = op(2); cmd_reset = op(3); mode_auto = op(4);
        sp = op(5); f_man = op(6); u_valve = op(7);
        inj_sensor = op(8); inj_comms = op(9); inj_dry = op(10); inj_estop = op(11); inj_trip = op(12);
    case 1   % pre-start permissives: start ignored while dry-run / restart delay active
        cmd_start = pw(t,2,1) + pw(t,8,1) + pw(t,25,1);
        inj_dry = double(t < 20);
    case 2   % manual speed command, bounded
        mode_auto = 0; cmd_start = pw(t,8,1); cmd_stop = pw(t,70,1);
        f_man = 40; if t >= 30, f_man = 48; end; if t >= 50, f_man = 55; end
    case 3   % auto setpoint tracking
        cmd_start = pw(t,8,1);
    case 4   % setpoint step and load disturbances
        cmd_start = pw(t,8,1);
        if t >= 60, sp = 2.2; end
        if t >= 90, u_valve = 1.0; end
        if t >= 120, u_valve = 0.3; end
    case 5   % high pressure: manual full speed, demand closes
        mode_auto = 0; cmd_start = pw(t,8,1); f_man = 50;
        if t >= 40, u_valve = 0.2; end
    case 51  % low pressure at max frequency (burst / large demand)
        cmd_start = pw(t,8,1);
        if t >= 40, u_valve = 4.0; end
    case 52  % dry-run: suction level lost
        cmd_start = pw(t,8,1);
        inj_dry = double(t >= 40);
    case 6   % sensor fault
        cmd_start = pw(t,8,1); cmd_reset = pw(t,72,1);
        inj_sensor = double(t >= 40 && t < 70);
    case 7   % drive trip, reset, controlled return to service
        cmd_start = pw(t,8,1) + pw(t,75,1); cmd_reset = pw(t,62,1);
        inj_trip = double(t >= 40 && t < 60);
    case 8   % communications loss
        cmd_start = pw(t,8,1); cmd_reset = pw(t,60,1);
        inj_comms = double(t >= 40 && t < 55);
    case 9   % emergency stop with start button held (no auto-restart)
        cmd_start = double(t >= 8); cmd_reset = pw(t,52,1);
        inj_estop = double(t >= 40 && t < 50);
    case 10  % controller restart with start held: must not start
        cmd_start = 1;
    case 11  % minimum run time: early stop request ignored, later one accepted
        cmd_start = pw(t,8,1); cmd_stop = pw(t,15,1) + pw(t,22,1);
    case 12  % Auto -> Manual -> Auto transfer
        cmd_start = pw(t,8,1); f_man = 40;
        mode_auto = double(t < 40 || t >= 70);
    case 13  % motor overload (jammed rotor): current above 110 % of rated, no drive fault bit
        cmd_start = pw(t,8,1); cmd_reset = pw(t,62,1);
        if t >= 40 && t < 60, inj_trip = 2; end
    case 14  % out-of-range setpoint requests (clamped to 2.0-2.8 bar)
        cmd_start = pw(t,8,1);
        if t >= 40, sp = 3.5; end
        if t >= 80, sp = 1.0; end
end

function y = pw(t, t0, w)
y = double((t >= t0) && (t < t0 + w));
