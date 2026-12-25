"""Every business assumption in one place. All values are illustrative, not Urban Company data."""

SEED = 42
HISTORY_START = "2026-06-01"
HISTORY_END = "2026-11-30"
HORIZON_DAYS = 14          # days forecast beyond HISTORY_END
PLANNING_DAYS = 7          # window used by gap analysis and simulator

SLOTS = ["Morning", "Afternoon", "Evening"]   # 08-12, 12-16, 16-20
SLOT_MINUTES = 240
SLOT_DEMAND_SHARE = {"Morning": 0.40, "Afternoon": 0.25, "Evening": 0.35}
SLOT_WORK_PROB = {"Morning": 0.92, "Afternoon": 0.80, "Evening": 0.90}  # share of partners rostered per slot
UNPLANNED_LEAVE = 0.05
SHOW_UP = 1 - UNPLANNED_LEAVE

# name: (latitude, longitude, demand weight, partner supply factor vs. requirement). Coordinates are approximate.
MARKETS = {
    "Sector 56":        (28.423, 77.100, 1.35, 0.62),
    "Sector 57":        (28.418, 77.082, 1.10, 1.05),
    "Sector 65":        (28.398, 77.070, 1.15, 0.68),
    "Sector 49":        (28.413, 77.050, 0.90, 1.00),
    "Sector 14":        (28.472, 77.045, 0.75, 1.30),
    "DLF Phase 1":      (28.475, 77.098, 0.95, 1.10),
    "DLF Phase 3":      (28.494, 77.094, 1.20, 1.40),
    "Golf Course Road": (28.450, 77.098, 1.30, 0.95),
    "Sohna Road":       (28.405, 77.040, 1.20, 0.75),
    "MG Road":          (28.480, 77.075, 0.80, 1.35),
    "Palam Vihar":      (28.508, 77.035, 0.70, 1.05),
    "Sector 82":        (28.392, 76.968, 0.60, 0.85),
}
NEARBY_KM = 8.0

# job = minutes on the job; travel = buffer; take = commission share of order value
# supplies = platform-borne consumables per job (Rs); rework = warranty provision (share of order value)
CATEGORIES = {
    "Cleaning":         dict(share=0.25, price=1500, job=105, travel=15, take=0.27, supplies=110, rework=0.02, weekend=1.45),
    "Beauty":           dict(share=0.28, price=1200, job=65,  travel=15, take=0.26, supplies=140, rework=0.01, weekend=1.35),
    "Plumbing":         dict(share=0.16, price=450,  job=45,  travel=15, take=0.22, supplies=15,  rework=0.04, weekend=1.10),
    "Electrical":       dict(share=0.14, price=450,  job=45,  travel=15, take=0.22, supplies=15,  rework=0.03, weekend=1.05),
    "Appliance Repair": dict(share=0.17, price=800,  job=65,  travel=15, take=0.25, supplies=40,  rework=0.05, weekend=1.15),
}
MONTH_SEASON = {  # June..November
    "Cleaning":         {6: 0.92, 7: 0.90, 8: 0.95, 9: 1.00, 10: 1.22, 11: 1.15},
    "Beauty":           {6: 0.92, 7: 0.90, 8: 1.00, 9: 0.97, 10: 1.14, 11: 1.20},
    "Plumbing":         {6: 0.95, 7: 1.18, 8: 1.15, 9: 1.03, 10: 0.92, 11: 0.90},
    "Electrical":       {6: 1.08, 7: 1.10, 8: 1.05, 9: 0.98, 10: 1.08, 11: 0.92},
    "Appliance Repair": {6: 1.30, 7: 1.15, 8: 1.02, 9: 0.96, 10: 0.88, 11: 0.82},
}
BASE_DAILY_DEMAND = 450       # city-wide requests per average day
CANCEL_RATE = 0.065

PLATFORM_FEE = 49             # Rs per completed job, paid by customer
GATEWAY_PCT = 0.02            # of order value
SUPPORT_COST = 25             # Rs per completed job (support + insurance)
LOST_BOOKING_COST = 20        # Rs per cancelled or unfulfilled booking
PEAK_BONUS = 60               # Rs per completed weekend-evening job (historical incentive)
FESTIVE_BONUS = 40            # Rs per job in short-supply markets, Oct-Nov (historical incentive)

# Scenario-simulator assumptions (editable in the UI where marked)
SIM = dict(
    partner_weekly_cost=1500,   # onboarding amortised + minimum-earnings support, Rs per new partner-week (editable)
    incentive_uplift_per_50=0.05,  # +5% partner-slot supply per Rs 50 per job (editable, unvalidated)
    incentive_uplift_cap=0.15,
    moved_partner_efficiency=0.85,  # capacity retained after moving to a nearby market
    move_weekly_allowance=600,      # travel allowance, Rs per moved partner-week
)
STATUS = dict(critical_below=0.80, watch_below=0.87, surplus_fulfilment=0.93, surplus_utilisation=0.45)
