#!/usr/bin/env python3
"""
Refrigerator Straw Coupled Thermo-Fluid, Thermoelectric (TEC), Phase-Change Material (PCM),
Hydraulic, and Battery Energy Simulation (Validated V2).

Models:
1. Pull-Apart Multi-Flute Helical Annular Heat Exchanger (Shah-London rectangular duct +
   Graetz thermal entry + Manlapaz-Churchill Dean-vortex enhancement, NTU-epsilon)
2. Hydraulics & Carbonation Safety (Darcy-Weisbach curved-duct laminar friction + minor losses
   + container hydrostatic lift vs. human oral suction comfort & CO2 cavitation limits)
3. Nonlinear Peltier Thermoelectric Cooler (coupled Seebeck, Joule, Fourier balance with
   hot-side skived-fin micro-blower R_th,h and cold-plate R_th,c)
4. Transient Enthalpy-Method Phase-Change Material (PCM) Thermal Capacitor in Open-Cell
   Copper Foam / Radial Fin Matrix across Pre-Chill & Discrete Multi-Sip Cycles
5. Battery & USB-C PD Energy Budget + Empty-Container Center-of-Gravity Tipping Stability
"""

from __future__ import annotations
import json
import math
from dataclasses import dataclass, asdict
from typing import List, Dict, Any


@dataclass
class SimParameters:
    # Beverage & Drinking Kinematics
    container_type: str = "can_355ml"       # 'can_355ml', 'bottle_355ml', 'pint_473ml'
    drink_volume_ml: float = 355.0
    T_drink_in_C: float = 22.0              # Initial beverage temp (°C)
    T_ambient_C: float = 25.0               # Ambient air temp (°C)
    sip_volume_ml: float = 20.0             # Volume per sip (mL)
    sip_flow_rate_ml_s: float = 8.0         # Volumetric flow during active sip (mL/s)
    sip_interval_s: float = 25.0            # Total cycle time from start of one sip to next (s)
    prechill_time_s: float = 240.0          # Battery pre-chill time before first sip (s); ignored if start_dock_charged
    start_dock_charged: bool = False        # True = grabbed ready-frozen from USB-C Desk Dock (0s wait)
    carbonated: bool = True                 # Evaluates CO2 outgassing shear & pressure-drop limits

    # Heat Exchanger Geometry: Pull-Apart 10-Start Helical Fluted Core in C11000/316L-Clad Bore
    hx_bore_diam_mm: float = 32.0           # Inner bore diameter of cold sleeve (mm)
    hx_active_len_mm: float = 82.0          # Active axial length of cold sleeve (mm)
    hx_num_starts: int = 10                 # Number of parallel helical channels
    hx_gap_height_mm: float = 0.72          # Radial channel gap height (mm)
    hx_pitch_mm: float = 60.0               # Axial advance per 360° turn (mm) -> ~1.37 turns
    hx_fin_land_mm: float = 1.0             # Width of helical flight sealing/fin land (mm)
    dip_tube_id_mm: float = 6.5             # Lower dip tube inner diameter (mm; OD = 8.5-9.0 mm)

    # PCM Thermal Buffer Core (Encapsulated in Brazed Open-Cell Copper Foam + Radial Fins)
    pcm_type: str = "bio_ester_2.5C"        # 'tetradecane_5.8C', 'bio_ester_2.5C', or 'water_ice_0C'
    pcm_mass_g: float = 48.0                # Active PCM mass (g)
    cu_matrix_mass_g: float = 44.0          # Copper cold sleeve + open-cell Cu foam spreader mass (g)
    R_th_pcm_to_wall_K_W: float = 0.0095    # Conduction resistance from Cu-foam PCM pores to bore wall (K/W)

    # Thermoelectric Cooler (Dual Custom High-COP Bismuth Telluride Peltier Sleeve) & Air Heat Sink
    tec_P_elec_max_W: float = 30.0          # Regulated max TEC electrical drive power (W)
    tec_N_couples: int = 254                # 2x 127-couple modules driven in sub-Imax high-COP regime
    tec_seebeck_per_couple_V_K: float = 0.000425  # Seebeck coefficient per couple (V/K)
    tec_R_elec_per_couple_ohm: float = 0.0125     # Electrical resistance per couple (Ohm)
    tec_K_th_per_couple_W_K: float = 0.0036       # Thermal conductance per couple (W/K)
    R_th_hotsink_K_W: float = 0.28          # Skived Cu/Al radial fin sink + dual-intake centrifugal blower (K/W)
    R_th_coldplate_K_W: float = 0.045       # Cold-side interface resistance into Cu-foam PCM core (K/W)
    blower_power_W: float = 1.5             # Centrifugal micro-blower + MCU/sensors active power (W)

    # Battery & USB-C Power Architecture
    battery_capacity_Wh: float = 27.4       # e.g., 2S 18650 (2x 3700mAh @ 3.7V = 27.4Wh) or 1x 21700 (18.5Wh) / 2x 21700 (37Wh)
    buck_efficiency: float = 0.93           # Synchronous buck converter efficiency
    usbc_pd_plugged_in: bool = False        # Live 45W/65W USB-C PD pass-through mode


PCM_LIBRARY = {
    "tetradecane_5.8C": {
        "name": "Food-Grade n-Tetradecane Paraffin (+5.8°C)",
        "T_melt_C": 5.8,
        "melt_band_K": 0.7,
        "latent_J_g": 227.0,
        "cp_solid_J_gK": 1.90,
        "cp_liquid_J_gK": 2.18,
        "density_g_cm3": 0.762,
        "freeze_clog_risk": False,
        "min_ctrl_temp_C": 3.0,
    },
    "bio_ester_2.5C": {
        "name": "Food-Safe Bio-Ester Eutectic (+2.5°C, Non-Clogging)",
        "T_melt_C": 2.5,
        "melt_band_K": 0.7,
        "latent_J_g": 212.0,
        "cp_solid_J_gK": 1.95,
        "cp_liquid_J_gK": 2.16,
        "density_g_cm3": 0.865,
        "freeze_clog_risk": False,
        "min_ctrl_temp_C": 0.6,  # Strictly > 0°C so stagnant water/soda can NEVER freeze solid in channels!
    },
    "water_ice_0C": {
        "name": "Purified Water/Ice (0.0°C, Requires Air-Break Drain Valve)",
        "T_melt_C": 0.0,
        "melt_band_K": 0.5,
        "latent_J_g": 333.5,
        "cp_solid_J_gK": 2.09,
        "cp_liquid_J_gK": 4.18,
        "density_g_cm3": 0.917,
        "freeze_clog_risk": True,
        "min_ctrl_temp_C": -1.5,
    },
}

CONTAINERS = {
    "can_355ml": {
        "label": "12 oz Aluminum Can (355 mL)",
        "vol_ml": 355.0,
        "height_mm": 122.0,
        "opening_min_mm": 14.8,
        "base_diam_mm": 54.0,
        "empty_mass_g": 13.5,
        "dip_len_mm": 132.0,
    },
    "bottle_355ml": {
        "label": "12 oz Longneck Glass Bottle (355 mL)",
        "vol_ml": 355.0,
        "height_mm": 232.0,
        "opening_min_mm": 17.2,
        "base_diam_mm": 61.0,
        "empty_mass_g": 205.0,
        "dip_len_mm": 242.0,
    },
    "pint_473ml": {
        "label": "16 oz Pint Glass (473 mL)",
        "vol_ml": 473.0,
        "height_mm": 148.0,
        "opening_min_mm": 86.0,
        "base_diam_mm": 63.0,
        "empty_mass_g": 310.0,
        "dip_len_mm": 158.0,
    },
}


def water_viscosity_Pa_s(T_C: float) -> float:
    """Dynamic viscosity of aqueous beverage (~3-5% dissolved solids/CO2 proxy)."""
    T_clamped = max(0.5, min(60.0, T_C))
    mu_water = 2.414e-5 * (10.0 ** (247.8 / (T_clamped + 273.15 - 140.0)))
    return mu_water * 1.06


def compute_hx_and_hydraulics(p: SimParameters, T_mean_C: float) -> Dict[str, float]:
    """
    Computes multi-start helical annular HX geometry, Reynolds & Dean numbers,
    convective heat transfer UA, NTU-effectiveness, and total suction pressure drop.
    """
    rho = 1015.0         # kg/m^3
    cp = 4100.0          # J/(kg*K)
    k_f = 0.585          # W/(m*K)
    mu = water_viscosity_Pa_s(T_mean_C)
    Pr = cp * mu / k_f

    # Helix geometry
    D_mean_m = (p.hx_bore_diam_mm - p.hx_gap_height_mm) * 1e-3
    R_curv_m = D_mean_m / 2.0
    circumference_m = math.pi * D_mean_m
    pitch_m = p.hx_pitch_mm * 1e-3
    helix_angle_rad = math.atan2(pitch_m, circumference_m)
    turns = p.hx_active_len_mm / p.hx_pitch_mm
    turn_len_m = math.hypot(circumference_m, pitch_m)
    L_helix_m = turns * turn_len_m

    # True radius of curvature of helix path: R_helix = R_cyl * (1 + (pitch / (2*pi*R_cyl))^2)
    R_helix_m = R_curv_m * (1.0 + (pitch_m / circumference_m) ** 2)

    # Normal channel width perpendicular to helical flow
    normal_pitch_m = circumference_m * math.sin(helix_angle_rad)
    W_ch_m = max(1.2e-3, (normal_pitch_m / p.hx_num_starts) - (p.hx_fin_land_mm * 1e-3))
    H_gap_m = p.hx_gap_height_mm * 1e-3

    D_h_m = (2.0 * W_ch_m * H_gap_m) / (W_ch_m + H_gap_m)
    A_flow_m2 = p.hx_num_starts * W_ch_m * H_gap_m

    V_dot_m3_s = p.sip_flow_rate_ml_s * 1e-6
    m_dot_kg_s = rho * V_dot_m3_s
    v_hx_m_s = V_dot_m3_s / A_flow_m2

    Re = rho * v_hx_m_s * D_h_m / mu
    De = Re * math.sqrt(D_h_m / (2.0 * R_helix_m))

    # Shah & London laminar rectangular duct fully-developed Nusselt (constant wall temp)
    alpha = min(H_gap_m, W_ch_m) / max(H_gap_m, W_ch_m)
    Nu_rect_fd = 7.541 * (
        1.0 - 2.610 * alpha + 4.970 * alpha**2 - 5.119 * alpha**3 + 2.702 * alpha**4 - 0.548 * alpha**5
    )

    # Thermal entry enhancement (Hausen / Graetz)
    Gz = D_h_m * Re * Pr / max(0.01, L_helix_m)
    Nu_entry = Nu_rect_fd + (0.0668 * Gz) / (1.0 + 0.04 * (Gz ** (2.0 / 3.0)))

    # Corrected Manlapaz-Churchill (1980) helical coil laminar Dean-vortex Nusselt correlation:
    # Nu_coil = [ (Nu_fd + 4.636/x1)^3 + 1.816 * (De / (1 + 1.15/Pr))^(3/2) ]^(1/3)
    if De > 2.0:
        x1 = (1.0 + 1342.0 / ((De**2) * Pr)) ** 2
        term_fd = Nu_rect_fd + 4.636 / x1
        term_dean = 1.816 * ((De / (1.0 + 1.15 / Pr)) ** 1.5)
        Nu_dean = (term_fd**3 + term_dean) ** (1.0 / 3.0)
    else:
        Nu_dean = Nu_rect_fd

    Nu = max(Nu_entry, Nu_dean)
    h_conv = Nu * k_f / D_h_m

    # Wetted heat transfer area:
    # Outer cold copper cylinder (0.15mm 316L sanitary cladding) + metallic inner fluted core acting as fin
    A_outer_m2 = p.hx_num_starts * W_ch_m * L_helix_m
    A_fins_and_inner_m2 = p.hx_num_starts * (2.0 * H_gap_m + W_ch_m) * L_helix_m
    # Removable aluminum/316L core thermally bridged via helical lands to outer cold cylinder
    eta_secondary = 0.48
    A_eff_m2 = A_outer_m2 + eta_secondary * A_fins_and_inner_m2

    R_conv_K_W = 1.0 / (h_conv * A_eff_m2)
    # Sanitary 0.18 mm 316L stainless inner cladding bonded to C11000 copper sleeve
    R_liner_K_W = 0.00018 / (16.2 * max(1e-4, A_outer_m2))
    R_total_pcm_to_fluid_K_W = p.R_th_pcm_to_wall_K_W + R_liner_K_W + R_conv_K_W
    UA_W_K = 1.0 / R_total_pcm_to_fluid_K_W

    C_dot_W_K = m_dot_kg_s * cp
    NTU = UA_W_K / C_dot_W_K
    effectiveness = 1.0 - math.exp(-NTU)

    # Hydraulics: Pressure drop in helical HX + lower dip tube + mouthpiece + hydrostatic head
    f_rect_Re = 96.0 * (
        1.0 - 1.3553 * alpha + 1.9467 * alpha**2 - 1.7012 * alpha**3 + 0.9564 * alpha**4 - 0.2537 * alpha**5
    )
    f_straight = f_rect_Re / max(1.0, Re)
    # Mishra & Gupta / White laminar helical curvature friction factor multiplier:
    # f_c / f_s = 1 + 0.033 * (log10(De))^4  for De > 11.6
    curvature_mult = (1.0 + 0.033 * (math.log10(max(1.0, De)) ** 4)) if De > 11.6 else 1.0
    f_hx = f_straight * curvature_mult
    dP_hx_Pa = f_hx * (L_helix_m / D_h_m) * 0.5 * rho * (v_hx_m_s**2) + 1.6 * 0.5 * rho * (v_hx_m_s**2)

    # Dip tube + mouthpiece pressure drop
    D_dip_m = p.dip_tube_id_mm * 1e-3
    L_dip_m = (CONTAINERS[p.container_type]["dip_len_mm"] + 42.0) * 1e-3
    A_dip_m2 = math.pi * (D_dip_m**2) / 4.0
    v_dip_m_s = V_dot_m3_s / A_dip_m2
    Re_dip = rho * v_dip_m_s * D_dip_m / mu
    f_dip = (64.0 / max(1.0, Re_dip)) if Re_dip < 2300 else (0.3164 / (Re_dip**0.25))
    dP_dip_Pa = f_dip * (L_dip_m / D_dip_m) * 0.5 * rho * (v_dip_m_s**2) + 1.4 * 0.5 * rho * (v_dip_m_s**2)

    # Hydrostatic lift (worst-case near bottom of container + pod height)
    H_lift_m = (CONTAINERS[p.container_type]["height_mm"] + p.hx_active_len_mm + 18.0) * 1e-3
    dP_hydro_Pa = rho * 9.81 * H_lift_m

    dP_friction_kPa = (dP_hx_Pa + dP_dip_Pa) / 1000.0
    dP_total_kPa = (dP_hx_Pa + dP_dip_Pa + dP_hydro_Pa) / 1000.0

    dead_vol_hx_ml = A_flow_m2 * L_helix_m * 1e6
    dead_vol_dip_ml = A_dip_m2 * L_dip_m * 1e6

    return {
        "W_ch_mm": W_ch_m * 1e3,
        "D_h_mm": D_h_m * 1e3,
        "turns": turns,
        "L_helix_mm": L_helix_m * 1e3,
        "A_outer_cm2": A_outer_m2 * 1e4,
        "A_eff_cm2": A_eff_m2 * 1e4,
        "v_hx_m_s": v_hx_m_s,
        "Re": Re,
        "De": De,
        "Nu": Nu,
        "h_conv_W_m2K": h_conv,
        "R_conv_K_W": R_conv_K_W,
        "UA_W_K": UA_W_K,
        "NTU": NTU,
        "effectiveness": effectiveness,
        "dP_hx_kPa": dP_hx_Pa / 1000.0,
        "dP_friction_kPa": dP_friction_kPa,
        "dP_hydro_kPa": dP_hydro_Pa / 1000.0,
        "dP_total_kPa": dP_total_kPa,
        "dead_vol_hx_ml": dead_vol_hx_ml,
        "dead_vol_total_ml": dead_vol_hx_ml + dead_vol_dip_ml,
    }


def solve_tec_cooling(p: SimParameters, T_pcm_C: float, P_elec_target_W: float) -> Dict[str, float]:
    """Solves coupled Peltier TEC equations with hot-side fin/blower and cold-plate resistances."""
    if P_elec_target_W <= 0.05:
        return {"Q_c_W": 0.0, "Q_h_W": 0.0, "P_elec_W": 0.0, "COP": 0.0, "T_h_C": p.T_ambient_C, "T_c_C": T_pcm_C}

    S = p.tec_N_couples * p.tec_seebeck_per_couple_V_K
    R = p.tec_N_couples * p.tec_R_elec_per_couple_ohm
    K = p.tec_N_couples * p.tec_K_th_per_couple_W_K

    T_pcm_K = T_pcm_C + 273.15
    T_amb_K = p.T_ambient_C + 273.15

    I = math.sqrt(P_elec_target_W / R) * 0.85
    T_c = T_pcm_K - 1.2
    T_h = T_amb_K + P_elec_target_W * 1.4 * p.R_th_hotsink_K_W

    for _ in range(25):
        dT_j = T_h - T_c
        disc = max(0.0, (S * dT_j) ** 2 + 4.0 * R * P_elec_target_W)
        I = (-(S * dT_j) + math.sqrt(disc)) / (2.0 * R)

        Q_c = S * I * T_c - 0.5 * (I**2) * R - K * (T_h - T_c)
        Q_h = S * I * T_h + 0.5 * (I**2) * R - K * (T_h - T_c)

        T_c = 0.5 * T_c + 0.5 * (T_pcm_K - Q_c * p.R_th_coldplate_K_W)
        T_h = 0.5 * T_h + 0.5 * (T_amb_K + Q_h * p.R_th_hotsink_K_W)

    Q_c_clamped = max(0.0, Q_c)
    P_actual = (I**2) * R + S * I * (T_h - T_c)
    cop = Q_c_clamped / P_actual if P_actual > 0 else 0.0

    return {
        "Q_c_W": Q_c_clamped,
        "Q_h_W": Q_h,
        "P_elec_W": P_actual,
        "I_amp": I,
        "V_volt": P_actual / max(1e-4, I),
        "COP": cop,
        "T_c_C": T_c - 273.15,
        "T_h_C": T_h - 273.15,
    }


class PCMBufferNode:
    """Enthalpy-method Phase Change Material + Copper Foam Matrix node."""

    def __init__(self, pcm_key: str, pcm_mass_g: float, cu_mass_g: float, T_init_C: float):
        spec = PCM_LIBRARY[pcm_key]
        self.spec = spec
        self.m_pcm = pcm_mass_g
        self.m_cu = cu_mass_g
        self.cp_cu = 0.385  # Copper specific heat J/(g*K) - much lower sensible penalty than Aluminum!
        self.T_m = spec["T_melt_C"]
        self.band = spec["melt_band_K"]
        self.L = spec["latent_J_g"]
        self.cp_s = spec["cp_solid_J_gK"]
        self.cp_l = spec["cp_liquid_J_gK"]

        self.T_low = self.T_m - 0.5 * self.band
        self.T_high = self.T_m + 0.5 * self.band
        self.C_solid_total = self.m_pcm * self.cp_s + self.m_cu * self.cp_cu
        self.C_liquid_total = self.m_pcm * self.cp_l + self.m_cu * self.cp_cu
        self.H_high = self.m_pcm * self.L + self.band * (0.5 * (self.C_solid_total + self.C_liquid_total))

        self.H = self.temp_to_enthalpy(T_init_C)

    def temp_to_enthalpy(self, T_C: float) -> float:
        if T_C <= self.T_low:
            return (T_C - self.T_low) * self.C_solid_total
        elif T_C >= self.T_high:
            return self.H_high + (T_C - self.T_high) * self.C_liquid_total
        else:
            frac_melted = (T_C - self.T_low) / self.band
            return frac_melted * self.H_high

    def enthalpy_to_temp_and_solid_frac(self) -> tuple[float, float]:
        if self.H <= 0.0:
            T = self.T_low + self.H / max(1e-3, self.C_solid_total)
            return T, 1.0
        elif self.H >= self.H_high:
            T = self.T_high + (self.H - self.H_high) / max(1e-3, self.C_liquid_total)
            return T, 0.0
        else:
            frac_melted = self.H / max(1e-3, self.H_high)
            T = self.T_low + frac_melted * self.band
            return T, 1.0 - frac_melted


def run_drink_simulation(p: SimParameters) -> Dict[str, Any]:
    """Runs time-resolved (dt = 0.25 s) coupled pre-chill + multi-sip consumption simulation."""
    pcm_spec = PCM_LIBRARY[p.pcm_type]
    container = CONTAINERS[p.container_type]
    hx = compute_hx_and_hydraulics(p, T_mean_C=0.5 * (p.T_drink_in_C + 8.0))

    T_start_pcm = pcm_spec["min_ctrl_temp_C"] if p.start_dock_charged else p.T_ambient_C
    eff_prechill_s = 0.0 if p.start_dock_charged else p.prechill_time_s
    pcm = PCMBufferNode(p.pcm_type, p.pcm_mass_g, p.cu_matrix_mass_g, T_init_C=T_start_pcm)

    dt = 0.25
    sip_duration_s = p.sip_volume_ml / p.sip_flow_rate_ml_s
    num_sips = math.ceil(p.drink_volume_ml / p.sip_volume_ml)
    total_drink_time_s = eff_prechill_s + num_sips * p.sip_interval_s

    rho = 1015.0
    cp = 4100.0
    C_dot_sip_W_K = (p.sip_flow_rate_ml_s * 1e-6 * rho) * cp
    UA_ambient_leak_W_K = 0.032  # Aerogel/vacuum-insulated jacket around PCM cylinder

    E_batt_used_J = 0.0
    E_batt_prechill_J = 0.0
    E_thermal_removed_from_drink_J = 0.0
    sip_records: List[Dict[str, float]] = []
    timeline: List[Dict[str, float]] = []

    current_sip_idx = -1
    sip_temp_accum = 0.0
    sip_steps = 0
    vol_consumed_ml = 0.0

    steps = int(total_drink_time_s / dt)
    for step in range(steps):
        t = step * dt
        T_pcm, solid_frac = pcm.enthalpy_to_temp_and_solid_frac()

        is_sipping = False
        if t >= eff_prechill_s and vol_consumed_ml < p.drink_volume_ml - 1e-6:
            t_in_drink = t - eff_prechill_s
            cycle_idx = int(t_in_drink // p.sip_interval_s)
            t_in_cycle = t_in_drink - cycle_idx * p.sip_interval_s
            if cycle_idx < num_sips and t_in_cycle < sip_duration_s:
                is_sipping = True
                if cycle_idx != current_sip_idx:
                    current_sip_idx = cycle_idx
                    sip_temp_accum = 0.0
                    sip_steps = 0

        # NTC Freeze-Guard Proportional Controller
        T_target_min = pcm_spec["min_ctrl_temp_C"]
        if T_pcm <= T_target_min:
            P_cmd = 1.6  # Idle hold power against ambient leak
        elif T_pcm <= T_target_min + 1.2:
            P_cmd = 1.6 + (p.tec_P_elec_max_W - 1.6) * ((T_pcm - T_target_min) / 1.2)
        else:
            P_cmd = p.tec_P_elec_max_W

        tec = solve_tec_cooling(p, T_pcm_C=T_pcm, P_elec_target_W=P_cmd)
        Q_leak_W = UA_ambient_leak_W_K * (p.T_ambient_C - T_pcm)

        if is_sipping:
            T_out_C = p.T_drink_in_C - hx["effectiveness"] * (p.T_drink_in_C - T_pcm)
            Q_sip_W = C_dot_sip_W_K * (p.T_drink_in_C - T_out_C)
            vol_step = min(p.sip_flow_rate_ml_s * dt, p.drink_volume_ml - vol_consumed_ml)
            vol_consumed_ml += vol_step
            E_thermal_removed_from_drink_J += Q_sip_W * dt
            sip_temp_accum += T_out_C
            sip_steps += 1
        else:
            T_out_C = T_pcm
            Q_sip_W = 0.0
            if sip_steps > 0 and current_sip_idx >= len(sip_records):
                sip_records.append({
                    "sip_number": current_sip_idx + 1,
                    "time_s": round(t, 1),
                    "avg_sip_outlet_C": round(sip_temp_accum / sip_steps, 2),
                    "delta_T_K": round(p.T_drink_in_C - (sip_temp_accum / sip_steps), 2),
                    "pcm_solid_frac_after": round(solid_frac, 3),
                    "pcm_temp_C": round(T_pcm, 2),
                })

        dH_dt = Q_sip_W + Q_leak_W - tec["Q_c_W"]
        pcm.H += dH_dt * dt

        P_sys_batt_W = (tec["P_elec_W"] / p.buck_efficiency) + (p.blower_power_W if tec["P_elec_W"] > 2.5 else 0.15)
        E_batt_used_J += P_sys_batt_W * dt
        if t < eff_prechill_s:
            E_batt_prechill_J += P_sys_batt_W * dt

        if step % 8 == 0:
            timeline.append({
                "t_s": round(t, 1),
                "T_pcm_C": round(T_pcm, 2),
                "solid_frac": round(solid_frac, 3),
                "is_sipping": is_sipping,
                "T_sip_out_C": round(T_out_C, 2) if is_sipping else None,
                "Q_sip_W": round(Q_sip_W, 1),
                "Q_tec_c_W": round(tec["Q_c_W"], 2),
                "COP": round(tec["COP"], 3),
                "T_hotsink_C": round(tec["T_h_C"], 1),
                "P_batt_W": round(P_sys_batt_W, 2),
            })

    if sip_steps > 0 and current_sip_idx >= len(sip_records):
        T_pcm_end, sf_end = pcm.enthalpy_to_temp_and_solid_frac()
        sip_records.append({
            "sip_number": current_sip_idx + 1,
            "time_s": round(total_drink_time_s, 1),
            "avg_sip_outlet_C": round(sip_temp_accum / sip_steps, 2),
            "delta_T_K": round(p.T_drink_in_C - (sip_temp_accum / sip_steps), 2),
            "pcm_solid_frac_after": round(sf_end, 3),
            "pcm_temp_C": round(T_pcm_end, 2),
        })

    avg_outlet_C = sum(s["avg_sip_outlet_C"] for s in sip_records) / max(1, len(sip_records))
    first_sip_C = sip_records[0]["avg_sip_outlet_C"] if sip_records else p.T_drink_in_C
    last_sip_C = sip_records[-1]["avg_sip_outlet_C"] if sip_records else p.T_drink_in_C
    worst_sip_C = max(s["avg_sip_outlet_C"] for s in sip_records) if sip_records else p.T_drink_in_C

    E_batt_used_Wh = E_batt_used_J / 3600.0
    E_th_removed_Wh = E_thermal_removed_from_drink_J / 3600.0
    effective_drink_COP = E_th_removed_Wh / max(1e-4, E_batt_used_Wh)
    drinks_per_charge = 999.0 if p.usbc_pd_plugged_in else (p.battery_capacity_Wh * 0.92) / max(0.1, E_batt_used_Wh)

    # Mass & Center-of-Gravity Tipping Analysis (Coaxial Collar vs Saddle-Low-CG)
    batt_mass_g = p.battery_capacity_Wh / 0.260  # ~260 Wh/kg high-energy Li-ion cells
    hotsink_tec_mass_g = 56.0
    enclosure_pcb_auger_mass_g = 54.0
    device_mass_g = p.pcm_mass_g + p.cu_matrix_mass_g + batt_mass_g + hotsink_tec_mass_g + enclosure_pcb_auger_mass_g

    m_rem_g = container["empty_mass_g"] + 15.0
    z_cg_cont_mm = container["height_mm"] * 0.35
    # Low-CG Saddle/Skirt Collar positions battery sleeves down alongside upper container body (CG at H - 12mm)
    z_cg_dev_skirt_mm = container["height_mm"] - 8.0
    z_cg_combined_mm = (m_rem_g * z_cg_cont_mm + device_mass_g * z_cg_dev_skirt_mm) / (m_rem_g + device_mass_g)
    tip_angle_skirt_deg = math.degrees(math.atan2(container["base_diam_mm"] / 2.0, z_cg_combined_mm))

    suction_ok = hx["dP_total_kPa"] <= 4.5
    carbonation_safe = (hx["dP_friction_kPa"] <= 2.2 and hx["v_hx_m_s"] <= 0.55) if p.carbonated else True
    dip_od_mm = p.dip_tube_id_mm + 2.5  # 9.0 mm OD insulated food-grade 316L/PEEK dip tube
    fits_opening = dip_od_mm <= (container["opening_min_mm"] - 1.5)

    return {
        "parameters": asdict(p),
        "hx_hydraulics": hx,
        "summary": {
            "num_sips": len(sip_records),
            "sip_duration_s": round(sip_duration_s, 2),
            "first_sip_outlet_C": round(first_sip_C, 2),
            "avg_sip_outlet_C": round(avg_outlet_C, 2),
            "last_sip_outlet_C": round(last_sip_C, 2),
            "worst_sip_outlet_C": round(worst_sip_C, 2),
            "avg_delta_T_K": round(p.T_drink_in_C - avg_outlet_C, 2),
            "peak_sip_cooling_power_W": round(max((pt["Q_sip_W"] for pt in timeline), default=0.0), 1),
            "E_thermal_removed_kJ": round(E_thermal_removed_from_drink_J / 1000.0, 2),
            "E_thermal_removed_Wh": round(E_th_removed_Wh, 2),
            "E_battery_prechill_Wh": round(E_batt_prechill_J / 3600.0, 2),
            "E_battery_per_drink_Wh": round(E_batt_used_Wh, 2),
            "system_effective_COP": round(effective_drink_COP, 3),
            "drinks_per_charge": round(drinks_per_charge, 2),
            "device_mass_g": round(device_mass_g, 1),
            "empty_container_tip_angle_deg": round(tip_angle_skirt_deg, 1),
            "suction_comfortable": suction_ok,
            "carbonation_safe": carbonation_safe,
            "fits_container_opening": fits_opening,
        },
        "sips": sip_records,
        "timeline": timeline,
    }


def run_tradeoff_sweeps():
    print("=" * 96)
    print("1. RECOMMENDED SPEC SIMULATION: Bio-Ester (+2.5°C) Cu-Foam PCM + 8-Flute Pull-Apart Helical Core")
    print("=" * 96)
    base = SimParameters()
    res = run_drink_simulation(base)
    s = res["summary"]
    h = res["hx_hydraulics"]
    print(f"HX Geometry: Bore={base.hx_bore_diam_mm}mm, L={base.hx_active_len_mm}mm, Starts={base.hx_num_starts}, "
          f"Gap={base.hx_gap_height_mm}mm, W_ch={h['W_ch_mm']:.2f}mm, Dh={h['D_h_mm']:.2f}mm, L_helix={h['L_helix_mm']:.1f}mm")
    print(f"HX Thermo-Fluids: v={h['v_hx_m_s']:.2f} m/s, Re={h['Re']:.0f}, Dean={h['De']:.0f}, Nu={h['Nu']:.2f}, "
          f"h={h['h_conv_W_m2K']:.0f} W/m²K, A_eff={h['A_eff_cm2']:.1f} cm², UA={h['UA_W_K']:.1f} W/K, "
          f"NTU={h['NTU']:.2f}, eps={h['effectiveness']:.3f}")
    print(f"Hydraulics: dP_HX={h['dP_hx_kPa']:.2f} kPa, dP_friction={h['dP_friction_kPa']:.2f} kPa, "
          f"dP_hydro={h['dP_hydro_kPa']:.2f} kPa -> TOTAL SUCTION = {h['dP_total_kPa']:.2f} kPa "
          f"(Dead Vol = {h['dead_vol_total_ml']:.1f} mL,HX={h['dead_vol_hx_ml']:.1f} mL)")
    print(f"Thermal Performance ({s['num_sips']} sips, 4-min battery pre-chill): First={s['first_sip_outlet_C']}°C | "
          f"Avg={s['avg_sip_outlet_C']}°C (dT=-{s['avg_delta_T_K']} K) | Last={s['last_sip_outlet_C']}°C | "
          f"Peak Sip Load={s['peak_sip_cooling_power_W']} W")
    print(f"Energy & Mass: Thermal Removed={s['E_thermal_removed_kJ']} kJ ({s['E_thermal_removed_Wh']} Wh_th) | "
          f"Battery Used={s['E_battery_per_drink_Wh']} Wh_e (Prechill={s['E_battery_prechill_Wh']} Wh_e) | "
          f"Sys COP={s['system_effective_COP']} | Cans/Charge={s['drinks_per_charge']} | Mass={s['device_mass_g']} g | "
          f"Empty Can Tip={s['empty_container_tip_angle_deg']}°")
    print("\nSip-by-Sip Progression (Every 3rd Sip):")
    for sr in res["sips"][::3] + ([res["sips"][-1]] if len(res["sips"]) % 3 != 1 else []):
        print(f"  Sip #{sr['sip_number']:2d} (t={sr['time_s']:5.1f}s): Outlet={sr['avg_sip_outlet_C']:5.2f}°C "
              f"(dT=-{sr['delta_T_K']:4.1f}K) | PCM Solid={sr['pcm_solid_frac_after']*100:5.1f}% | T_PCM={sr['pcm_temp_C']:4.2f}°C")

    print("\n" + "=" * 96)
    print("2. OPERATING MODE & ARCHITECTURE COMPARISON (355 mL Can @ 22°C -> Target <10°C)")
    print("=" * 96)
    configs = [
        ("A. No PCM Buffer (Direct 30W Inline TEC, 0s wait)",
         SimParameters(pcm_mass_g=0.5, cu_matrix_mass_g=18.0, prechill_time_s=0.0)),
        ("B. Impatient Start (Bio-Ester +2.5°C, 60s pre-chill)",
         SimParameters(prechill_time_s=60.0)),
        ("C. Standard Portable (Bio-Ester +2.5°C, 240s pre-chill)",
         SimParameters(prechill_time_s=240.0)),
        ("D. Full Battery Pre-Freeze (Bio-Ester +2.5°C, 420s pre-chill)",
         SimParameters(prechill_time_s=420.0)),
        ("E. Grab-from-USB-C-Dock (100% Frozen at t=0, Battery Sip)",
         SimParameters(start_dock_charged=True)),
        ("F. Slim Wand Form Factor (28g PCM, 18W TEC, 18.5Wh 21700)",
         SimParameters(pcm_mass_g=28.0, cu_matrix_mass_g=28.0, tec_P_elec_max_W=18.0, battery_capacity_Wh=18.5, prechill_time_s=240.0)),
        ("G. Water-Ice 0°C PCM + Drain Valve (Docked Start)",
         SimParameters(pcm_type="water_ice_0C", start_dock_charged=True)),
    ]
    print(f"{'Mode / Architecture':54s} | {'1st Sip':>7s} | {'Avg Out':>7s} | {'LastSip':>7s} | {'Avg dT':>6s} | {'Wh/Can':>6s} | {'Cans':>5s} | {'Mass':>5s}")
    print("-" * 116)
    for name, cfg in configs:
        r = run_drink_simulation(cfg)["summary"]
        print(f"{name:54s} | {r['first_sip_outlet_C']:5.1f}°C | {r['avg_sip_outlet_C']:5.1f}°C | "
              f"{r['last_sip_outlet_C']:5.1f}°C | {r['avg_delta_T_K']:5.1f}K | {r['E_battery_per_drink_Wh']:6.2f} | "
              f"{r['drinks_per_charge']:5.2f} | {r['device_mass_g']:4.0f}g")

    print("\n" + "=" * 96)
    print("3. CONTAINER COMPATIBILITY MATRIX (Standard Portable 240s Pre-Chill & Docked Instant Mode)")
    print("=" * 96)
    for ckey in ["can_355ml", "bottle_355ml", "pint_473ml"]:
        vol = CONTAINERS[ckey]["vol_ml"]
        out_port = run_drink_simulation(SimParameters(container_type=ckey, drink_volume_ml=vol))
        out_dock = run_drink_simulation(SimParameters(container_type=ckey, drink_volume_ml=vol, start_dock_charged=True))
        rs, rh = out_port["summary"], out_port["hx_hydraulics"]
        rd = out_dock["summary"]
        print(f"{CONTAINERS[ckey]['label']:36s} | Fit={str(rs['fits_container_opening']):4s} | dP={rh['dP_total_kPa']:4.2f}kPa "
              f"(CO2={str(rs['carbonation_safe']):4s}) | PortAvg={rs['avg_sip_outlet_C']:4.1f}°C ({rs['drinks_per_charge']:4.2f}x) | "
              f"DockAvg={rd['avg_sip_outlet_C']:4.1f}°C ({rd['drinks_per_charge']:4.2f}x) | Tip={rs['empty_container_tip_angle_deg']:4.1f}°")

    print("\n" + "=" * 96)
    print("4. KEY TRADE-OFF SENSITIVITIES (Docked / Pre-Frozen Start to Isolate HX & Sip Physics)")
    print("=" * 96)
    print("A) Channel Radial Gap H_gap (Effectiveness eps vs. Suction Effort dP & CO2 Foaming):")
    for gap in [0.40, 0.55, 0.70, 0.95, 1.30]:
        out = run_drink_simulation(SimParameters(hx_gap_height_mm=gap, start_dock_charged=True))
        rs, rh = out["summary"], out["hx_hydraulics"]
        print(f"   H_gap={gap:4.2f}mm -> UA={rh['UA_W_K']:5.1f}W/K, eps={rh['effectiveness']:.3f}, "
              f"dP_fric={rh['dP_friction_kPa']:4.2f}kPa, dP_tot={rh['dP_total_kPa']:4.2f}kPa, "
              f"AvgOut={rs['avg_sip_outlet_C']:5.2f}°C, CO2_Safe={rs['carbonation_safe']}")

    print("\nB) Sip Volumetric Flow Rate (Slow Sip 5 mL/s vs. Typical 8 mL/s vs. Fast Gulp 14 mL/s):")
    for q in [5.0, 8.0, 11.0, 14.0]:
        out = run_drink_simulation(SimParameters(sip_flow_rate_ml_s=q, start_dock_charged=True))
        rs, rh = out["summary"], out["hx_hydraulics"]
        print(f"   Flow={q:4.1f}mL/s -> NTU={rh['NTU']:.2f}, eps={rh['effectiveness']:.3f}, "
              f"PeakQ={rs['peak_sip_cooling_power_W']:5.0f}W, dP_tot={rh['dP_total_kPa']:4.2f}kPa, "
              f"AvgOut={rs['avg_sip_outlet_C']:5.2f}°C (dT=-{rs['avg_delta_T_K']:4.1f}K)")

    print("\nC) Inter-Sip Pause / Drinking Pace (Chugging 10s interval vs. Normal 25s vs. Casual 45s, Portable Mode):")
    for iv in [10.0, 18.0, 25.0, 40.0]:
        out = run_drink_simulation(SimParameters(sip_interval_s=iv, prechill_time_s=240.0))
        rs = out["summary"]
        print(f"   Interval={iv:4.1f}s -> 1stSip={rs['first_sip_outlet_C']:5.2f}°C, AvgOut={rs['avg_sip_outlet_C']:5.2f}°C, "
              f"LastSip={rs['last_sip_outlet_C']:5.2f}°C, Wh/Can={rs['E_battery_per_drink_Wh']:4.2f}, Cans/Charge={rs['drinks_per_charge']:4.2f}")


if __name__ == "__main__":
    run_tradeoff_sweeps()
    rec_res = run_drink_simulation(SimParameters())
    with open("/home/antigravity/refrigerator_straw/baseline_sim_results.json", "w") as f:
        json.dump(rec_res, f, indent=2)
