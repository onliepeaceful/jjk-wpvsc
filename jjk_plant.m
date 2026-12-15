function [mA_p, lsl_ok, estop_ok, drv_fault, I_motor, f_fb, comms_ok, p_true, Q] = jjk_plant(f_ref, run_req, state, u_valve, inj_sensor, inj_comms, inj_dry, inj_estop, inj_trip)
% SIMULATED drive + motor + pump + pressure node + sensor + fault injection.
% Simplified: slip neglected, no cavitation, current is an empirical estimate.
% All values are provisional demonstration values.

dt = 0.01;
H0 = 40; Qd0 = 12; Hd0 = 30;              % shutoff head (m), duty flow (m3/h), duty head (m)
b  = (H0 - Hd0)/Qd0^2;                    % pump curve coefficient
Kv = Qd0/sqrt(Hd0);                       % demand valve coefficient
C  = 2;                                   % hydraulic capacitance, (m3/h)/(m/s)
tauM = 0.5; tauS = 0.2;                   % motor speed lag, sensor lag (s)
ramp = 5; ramp_coast = 25;                % drive ramp and coast-down rates (Hz/s)
eta_p = 0.6; I0 = 2.4; Ir = 4.5; Pm = 2200;

persistent f nu H ps
if isempty(f)
    f = 0; nu = 0; H = 0; ps = 0;
end

% ---- drive: protection and hardwired E-stop take precedence over software
if ((inj_trip > 0.5) && (inj_trip < 1.5)) || (inj_estop > 0.5) || (state > 5.5)
    target = 0; rate = ramp_coast;        % coast / safe torque off
elseif run_req > 0.5
    target = f_ref; rate = ramp;
else
    target = 0; rate = ramp;
end
f  = f + min(max(target - f, -rate*dt), rate*dt);
nu = nu + dt*(f/50 - nu)/tauM;

% ---- hydraulics
Qp  = sqrt(max(H0*nu^2 - H, 0)/b);
Qdm = Kv*max(u_valve, 0.02)*sqrt(max(H, 0));
H   = max(H + dt*(Qp - Qdm)/C, 0);
ps  = ps + dt*(H*0.0981 - ps)/tauS;

% ---- outputs
p_true = H*0.0981;
mA_p = 4 + 16*ps/6;
if inj_sensor > 0.5, mA_p = 0; end
Psh = 2.725*Qp*H/eta_p;
I_motor = 0; if f > 1, I_motor = I0 + (Ir - I0)*Psh/Pm; end
if (inj_trip > 1.5) && (f > 1), I_motor = 6.0; end   % jammed rotor / overload (no drive fault bit)
f_fb = f; Q = Qp;
lsl_ok    = double(inj_dry   < 0.5);
estop_ok  = double(inj_estop < 0.5);
drv_fault = double((inj_trip > 0.5) && (inj_trip < 1.5));
comms_ok  = double(inj_comms < 0.5);
