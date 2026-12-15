function [f_ref, run_req, state, alarm_word, p_bar] = jjk_controller(mA_p, lsl_ok, estop_ok, drv_fault, I_motor, f_fb, comms_ok, cmd_start, cmd_stop, cmd_reset, mode_auto, sp_in, f_man)
% JJK-WPVSC controller: state machine, PI (auto), alarms and interlocks.
% Fixed-step 0.01 s. All values are provisional demonstration values.
%
% States : 0 STOPPED, 1 READY, 2 STARTING, 3 RUN_MAN, 4 RUN_AUTO, 5 STOPPING, 6 FAULT
% Alarms : bit0 A01 sensor, bit1 A02 high P, bit2 A03 low P at fmax, bit3 A04 dry-run,
%          bit4 A05 drive trip/overload, bit5 A06 comms loss, bit6 A07 E-stop

dt = 0.01;  Ts = 0.1;                 % model step, controller scan
fmin = 30;  fmax = 50;                % Hz
Kp = 10;    Ti = 3;                   % PI: Hz/bar, s
sp_min = 2.0; sp_max = 2.8;           % bar, setpoint bounds
p_hi = 3.5; t_hi = 2;                 % A02: bar, s
p_lo = 1.0; t_lo = 20; f_lo = 49;     % A03: bar, s, Hz
I_trip = 1.1*4.5;                     % A05: A (110 % of rated)
t_comm = 2;                           % A06: s
t_restart = 6; t_minrun = 3;          % anti-cycling (scaled down for simulation)

persistent st lat pend integ f_cmd t_pi t_stop t_run c_hi c_lo c_comm p_start p_stop p_reset
if isempty(st)
    st = 0; lat = zeros(1,7); pend = false; integ = 0; f_cmd = 0; t_pi = 0;
    t_stop = 0; t_run = 0; c_hi = 0; c_lo = 0; c_comm = 0;
    p_start = 0; p_stop = 0; p_reset = 0;
end

% ---- measurement and scaling (4-20 mA, 0-6 bar)
sensor_ok = (mA_p >= 3.8) && (mA_p <= 20.5);
p_bar = (mA_p - 4)/16*6;
sp = min(max(sp_in, sp_min), sp_max);

% ---- button edges (no restart from a held button)
e_start = (cmd_start > 0.5) && (p_start <= 0.5);
e_stop  = (cmd_stop  > 0.5) && (p_stop  <= 0.5);
e_reset = (cmd_reset > 0.5) && (p_reset <= 0.5);
p_start = cmd_start; p_stop = cmd_stop; p_reset = cmd_reset;

% ---- alarm conditions
running = (st == 3) || (st == 4);
if sensor_ok && (p_bar > p_hi), c_hi = c_hi + dt; else c_hi = 0; end
if sensor_ok && (p_bar < p_lo) && (f_fb >= f_lo) && running, c_lo = c_lo + dt; else c_lo = 0; end
if comms_ok < 0.5, c_comm = c_comm + dt; else c_comm = 0; end
c = zeros(1,7);
c(1) = double(~sensor_ok);
c(2) = double(c_hi   >= t_hi);
c(3) = double(c_lo   >= t_lo);
c(4) = double(lsl_ok < 0.5);
c(5) = double((drv_fault > 0.5) || (I_motor > I_trip));
c(6) = double(c_comm >= t_comm);
c(7) = double(estop_ok < 0.5);
immediate  = (c(4) > 0) || (c(5) > 0) || (c(7) > 0);   % remove run, coast
controlled = (c(1) > 0) || (c(2) > 0) || (c(3) > 0) || (c(6) > 0);   % ramp stop

% ---- alarm response while energised
energised = (st >= 2) && (st <= 5);
if energised
    if immediate
        lat = max(lat, c); st = 6; pend = false;
    elseif controlled
        lat = max(lat, c); pend = true;
        if st ~= 5, st = 5; end
    end
end

% ---- timers
if (st == 0) || (st == 1), t_stop = t_stop + dt; else t_stop = 0; end
if (st == 3) || (st == 4), t_run = t_run + dt; else t_run = 0; end

perm = sensor_ok && (lsl_ok > 0.5) && (estop_ok > 0.5) && (drv_fault < 0.5) ...
       && (comms_ok > 0.5) && ~any(lat > 0);

run_req = 0;
switch st
    case 0   % STOPPED
        f_cmd = 0;
        if perm && (t_stop >= t_restart), st = 1; end
    case 1   % READY
        f_cmd = 0;
        if ~perm
            st = 0;
        elseif e_start
            st = 2; f_cmd = fmin;
        end
    case 2   % STARTING
        run_req = 1; f_cmd = fmin;
        if e_stop
            st = 5;
        elseif f_fb >= fmin - 0.5
            if mode_auto > 0.5
                st = 4; integ = min(max(f_cmd - Kp*(sp - p_bar), fmin), fmax); t_pi = 0;
            else
                st = 3;
            end
        end
    case 3   % RUN_MAN
        run_req = 1;
        f_cmd = min(max(f_man, fmin), fmax);
        if mode_auto > 0.5
            st = 4; integ = min(max(f_cmd - Kp*(sp - p_bar), fmin), fmax); t_pi = 0;   % bumpless
        elseif e_stop && (t_run >= t_minrun)
            st = 5;
        end
    case 4   % RUN_AUTO
        run_req = 1;
        t_pi = t_pi + dt;
        if t_pi >= Ts - 1e-9
            t_pi = 0;
            e = sp - p_bar;
            integ = min(max(integ + Kp*e*Ts/Ti, fmin), fmax);   % clamped = anti-windup
            f_cmd = min(max(Kp*e + integ, fmin), fmax);
        end
        if mode_auto < 0.5
            st = 3;
        elseif e_stop && (t_run >= t_minrun)
            st = 5;
        end
    case 5   % STOPPING (controlled ramp stop)
        f_cmd = 0;
        if f_fb < 0.5
            if pend, st = 6; else st = 0; end
            pend = false;
        end
    otherwise % 6 FAULT (latched until authorised reset)
        f_cmd = 0;
        if e_reset && (sum(c) == 0)
            lat = zeros(1,7); st = 0;
        end
end

f_ref = f_cmd;
state = st;
alarm_word = sum((2.^(0:6)) .* max(lat, c));
