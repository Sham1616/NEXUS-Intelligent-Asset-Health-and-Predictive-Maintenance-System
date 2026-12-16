from datetime import date, datetime, timedelta, timezone
from typing import List

from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.database.session import SessionLocal
from app.ml.features import DEFAULT_SENSOR_SPECS
from app.ml.predictor import ModelUnavailableError, ml_predictor
from app.ml.train import DEFAULT_MODEL_PATH, train_and_save_models
from app.models.asset import Asset
from app.models.sensor import SensorReading
from app.models.user import User
from app.models.work_order import MaintenanceRecord, WorkOrder
from app.services.prediction_service import run_prediction_for_asset
from app.services.sensor_service import ensure_default_sensor_configs
from app.simulator.profiles import generate_progressive_readings


DEMO_USERS = [
    {
        "email": "admin@nexus.io",
        "full_name": "Elena Vance",
        "password": "Admin@123!",
        "role": "admin",
        "department": "Reliability Engineering",
        "phone": "+1-555-0101",
    },
    {
        "email": "manager@nexus.io",
        "full_name": "Marcus Thorne",
        "password": "Manager@123!",
        "role": "maintenance_manager",
        "department": "Plant Operations",
        "phone": "+1-555-0102",
    },
    {
        "email": "ops.manager@nexus.io",
        "full_name": "Priya Nair",
        "password": "Manager@123!",
        "role": "maintenance_manager",
        "department": "Facilities & HVAC",
        "phone": "+1-555-0103",
    },
    {
        "email": "tech1@nexus.io",
        "full_name": "Daniel Brooks",
        "password": "Tech@123!",
        "role": "technician",
        "department": "Rotating Equipment",
        "phone": "+1-555-0201",
    },
    {
        "email": "tech2@nexus.io",
        "full_name": "Sofia Alvarez",
        "password": "Tech@123!",
        "role": "technician",
        "department": "HVAC & Chillers",
        "phone": "+1-555-0202",
    },
    {
        "email": "tech3@nexus.io",
        "full_name": "Liam O'Connor",
        "password": "Tech@123!",
        "role": "technician",
        "department": "Power & Vertical Transport",
        "phone": "+1-555-0203",
    },
]

DEMO_ASSETS = [
    ("PUMP-001", "Primary Chilled Water Pump A", "Pump", "Basement Mechanical Room B2", "Tower A", "Grundfos", "CR-95-3", "SN-GF-9001", "critical", 8400),
    ("PUMP-002", "Condenser Booster Pump B", "Pump", "Utility Plant Bay 1", "Central Plant", "Flowserve", "Mark-3 ANSI", "SN-FS-9002", "healthy", 4100),
    ("PUMP-003", "Boiler Feedwater Pump C", "Pump", "Thermal Wing Room 104", "Central Plant", "KSB", "Multitec A50", "SN-KS-9003", "degrading", 19200),
    ("CHIL-001", "Centrifugal Chiller Unit 1", "Chiller", "Central Plant Mezzanine", "Central Plant", "Trane", "CVHF-950", "SN-TR-8101", "degrading", 26500),
    ("CHIL-002", "Magnetic Bearing Chiller 2", "Chiller", "Central Plant Mezzanine", "Central Plant", "York", "YMC2-1200", "SN-YK-8102", "healthy", 6200),
    ("CHIL-003", "Process Glycol Chiller 3", "Chiller", "West Wing Cooling Bay", "Lab Wing", "Carrier", "30XA-450", "SN-CR-8103", "critical", 34800),
    ("GEN-001", "Emergency Diesel Generator 1", "Generator", "Power House North", "Power Annex", "Caterpillar", "C32-1000kW", "SN-CT-7001", "healthy", 2800),
    ("GEN-002", "Standby Turbine Generator 2", "Generator", "Power House South", "Power Annex", "Cummins", "QSK60-G6", "SN-CM-7002", "degrading", 18400),
    ("GEN-003", "Backup Microgrid Generator 3", "Generator", "Data Center Perimeter", "Tower B", "Kohler", "KD1250", "SN-KH-7003", "healthy", 3900),
    ("AHU-001", "Main Atrium Air Handling Unit", "AHU", "Penthouse Mechanical 1", "Tower A", "Daikin", "Vision-AHU-40", "SN-DK-6101", "healthy", 9400),
    ("AHU-002", "Cleanroom HEPA AHU-2", "AHU", "Floor 3 Mechanical Chase", "Lab Wing", "Johnson Controls", "Solution-YC", "SN-JC-6102", "critical", 38200),
    ("AHU-003", "East Wing Supply AHU-3", "AHU", "Roof Deck East", "Tower B", "Carrier", "39HQ-18", "SN-CR-6103", "healthy", 7100),
    ("ELEV-001", "Passenger Traction Elevator E1", "Elevator", "Core Shaft A1", "Tower A", "Otis", "SkyRise-200", "SN-OT-5001", "healthy", 11200),
    ("ELEV-002", "Heavy Freight Elevator E2", "Elevator", "Service Core B2", "Tower B", "Schindler", "7000-Freight", "SN-SC-5002", "degrading", 29500),
    ("ELEV-003", "Executive Express Lift E3", "Elevator", "Core Shaft A3", "Tower A", "KONE", "MonoSpace-700", "SN-KN-5003", "healthy", 5400),
    ("PUMP-004", "Auxiliary Stormwater Pump D", "Pump", "Sub-Basement Sump", "Tower B", "Sulzer", "ABS-XFP", "SN-SZ-9004", "healthy", 0),
]


def seed_database(db: Session | None = None) -> None:
    own_session = db is None
    session = db or SessionLocal()
    try:
        ensure_default_sensor_configs(session)

        # Ensure ML model exists before generating initial predictions
        try:
            ml_predictor.load_bundle()
        except ModelUnavailableError:
            train_and_save_models(model_path=DEFAULT_MODEL_PATH)
            ml_predictor.load_bundle(force_reload=True)

        # Seed users idempotently
        users_by_email: dict[str, User] = {}
        for u in DEMO_USERS:
            existing_u = session.query(User).filter(User.email == u["email"]).first()
            if not existing_u:
                existing_u = User(
                    email=u["email"],
                    full_name=u["full_name"],
                    hashed_password=hash_password(u["password"]),
                    role=u["role"],
                    department=u["department"],
                    phone=u["phone"],
                    is_active=True,
                )
                session.add(existing_u)
                session.flush()
            users_by_email[u["email"]] = existing_u

        # Seed assets idempotently
        seeded_assets: List[Asset] = []
        created_new_assets = False
        for idx, item in enumerate(DEMO_ASSETS):
            code, name, a_type, loc, bldg, mfg, model_no, serial_no, profile, base_rt = item
            asset = session.query(Asset).filter(Asset.asset_code == code).first()
            if not asset:
                created_new_assets = True
                asset = Asset(
                    asset_code=code,
                    name=name,
                    asset_type=a_type,
                    description=f"Industrial {a_type.lower()} monitored via NEXUS condition-based telemetry.",
                    location=loc,
                    building=bldg,
                    manufacturer=mfg,
                    model_number=model_no,
                    serial_number=serial_no,
                    installation_date=date(2021, 3, 15) + timedelta(days=idx * 45),
                    last_maintenance_date=date.today() - timedelta(days=30 + idx * 7) if base_rt > 0 else None,
                    operational_status="Operational",
                    simulation_profile=profile,
                    prediction_status="insufficient_data",
                )
                session.add(asset)
                session.flush()
            seeded_assets.append(asset)

        session.commit()

        # Seed historical sensor telemetry & predictions only for assets with 0 readings (excluding PUMP-004 new asset demo)
        now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
        tech1 = users_by_email["tech1@nexus.io"]
        tech2 = users_by_email["tech2@nexus.io"]
        tech3 = users_by_email["tech3@nexus.io"]
        manager = users_by_email["manager@nexus.io"]

        for idx, asset in enumerate(seeded_assets):
            if asset.asset_code == "PUMP-004":
                # Keep newly registered asset with 0 readings to demonstrate Insufficient Data edge case
                continue

            existing_readings = (
                session.query(SensorReading).filter(SensorReading.asset_id == asset.id).count()
            )
            if existing_readings > 0:
                continue

            profile = asset.simulation_profile
            _, _, _, t_min, t_max, *_ = DEFAULT_SENSOR_SPECS[asset.asset_type]["temperature"]
            _, _, _, v_min, v_max, *_ = DEFAULT_SENSOR_SPECS[asset.asset_type]["vibration"]
            _, _, _, p_min, p_max, *_ = DEFAULT_SENSOR_SPECS[asset.asset_type]["pressure"]
            _, _, _, pw_min, pw_max, *_ = DEFAULT_SENSOR_SPECS[asset.asset_type]["power_consumption"]

            prev = {
                "temperature": (t_min + t_max) * 0.5,
                "vibration": (v_min + v_max) * 0.5,
                "pressure": (p_min + p_max) * 0.5,
                "power_consumption": (pw_min + pw_max) * 0.5,
                "runtime_hours": float(DEMO_ASSETS[idx][9]),
            }

            # 10 historical steps over the past 10 hours/days for rich trend charts
            steps = 10
            for step in range(steps):
                ts = now - timedelta(hours=(steps - 1 - step) * 6)
                # Gradually transition degrading/critical assets toward their profile
                effective_profile = "healthy" if (profile != "healthy" and step < 3) else profile
                vals = generate_progressive_readings(asset.asset_type, effective_profile, prev, step + 1)
                prev = vals
                for s_type, s_val in vals.items():
                    unit, _, _, n_min, n_max, w_max, _ = DEFAULT_SENSOR_SPECS[asset.asset_type][s_type]
                    is_anom = s_type != "runtime_hours" and (
                        s_val > w_max or (s_type == "pressure" and s_val < n_min)
                    )
                    session.add(
                        SensorReading(
                            asset_id=asset.id,
                            sensor_type=s_type,
                            value=s_val,
                            unit=unit,
                            timestamp=ts,
                            data_source="seed",
                            is_anomaly=is_anom,
                            is_late=False,
                        )
                    )
                asset.last_sensor_at = ts

            session.commit()
            run_prediction_for_asset(session, asset.id)

        # Assign auto-created work orders & add sample completed maintenance records if none exist
        if session.query(MaintenanceRecord).count() == 0 and created_new_assets:
            open_wos = session.query(WorkOrder).order_by(WorkOrder.id.asc()).all()
            techs = [tech1, tech2, tech3]
            for i, wo in enumerate(open_wos):
                if i < len(techs):
                    wo.assigned_technician_id = techs[i].id
                    wo.status = "In Progress" if i == 0 else "Assigned"
                    wo.maintenance_notes = "Initial inspection dispatched by predictive maintenance engine."

            # Add 2 historical completed work orders + maintenance records for dashboard activity
            healthy_pump = session.query(Asset).filter(Asset.asset_code == "PUMP-002").first()
            healthy_chiller = session.query(Asset).filter(Asset.asset_code == "CHIL-002").first()
            if healthy_pump:
                comp_time = now - timedelta(days=4)
                wo_done1 = WorkOrder(
                    work_order_number="WO-2026-9001",
                    asset_id=healthy_pump.id,
                    title="Quarterly Bearing Lubrication & Alignment Check",
                    description="Preventive vibration & bearing inspection on Condenser Booster Pump B.",
                    priority="Medium",
                    assigned_technician_id=tech1.id,
                    created_by_id=manager.id,
                    status="Completed",
                    due_date=comp_time,
                    maintenance_notes="Laser aligned shaft coupling within 0.03 mm tolerance.",
                    completion_report="Completed lubrication and laser shaft alignment. Vibration returned to nominal 1.8 mm/s.",
                    completed_at=comp_time,
                )
                session.add(wo_done1)
                session.flush()
                session.add(
                    MaintenanceRecord(
                        asset_id=healthy_pump.id,
                        work_order_id=wo_done1.id,
                        performed_by_id=tech1.id,
                        maintenance_type="Preventive",
                        summary=wo_done1.completion_report or "",
                        parts_replaced="Shaft coupling elastomer insert",
                        downtime_hours=2.5,
                        performed_at=comp_time,
                    )
                )
            if healthy_chiller:
                comp_time2 = now - timedelta(days=2)
                wo_done2 = WorkOrder(
                    work_order_number="WO-2026-9002",
                    asset_id=healthy_chiller.id,
                    title="Condenser Tube Cleaning & Refrigerant Audit",
                    description="Scheduled preventive cleaning to maintain optimal heat transfer approach temperature.",
                    priority="Low",
                    assigned_technician_id=tech2.id,
                    created_by_id=manager.id,
                    status="Completed",
                    due_date=comp_time2,
                    maintenance_notes="Brushed condenser tubes and verified subcooling.",
                    completion_report="Condenser tubes descaled and refrigerant charge verified within OEM spec.",
                    completed_at=comp_time2,
                )
                session.add(wo_done2)
                session.flush()
                session.add(
                    MaintenanceRecord(
                        asset_id=healthy_chiller.id,
                        work_order_id=wo_done2.id,
                        performed_by_id=tech2.id,
                        maintenance_type="Preventive",
                        summary=wo_done2.completion_report or "",
                        parts_replaced="None",
                        downtime_hours=3.0,
                        performed_at=comp_time2,
                    )
                )
            session.commit()

    finally:
        if own_session:
            session.close()


if __name__ == "__main__":
    seed_database()
    print("NEXUS demo database seeded successfully.")
