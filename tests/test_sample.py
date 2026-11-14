from pathlib import Path

from airline_engine.data_loader import load_flights
from airline_engine.lifecycle import Engine


ROOT = Path(__file__).resolve().parents[1]


def test_sample_command_stream_smoke(tmp_path):
    flights = load_flights(ROOT / "data/sample/flights.csv", ROOT / "data/sample/fare_buckets.csv")
    engine = Engine(flights)
    engine.process_file(ROOT / "data/sample/commands.txt")
    engine.write_reports(tmp_path)
    assert len(engine.availability_rows) == 30
    assert (tmp_path / "pnr_fares.csv").exists()
    assert (tmp_path / "pnr_events.csv").exists()
    assert (tmp_path / "availability.csv").exists()
    assert engine.pnrs["PNR018"].status == "BOOKED"
    assert engine.pnrs["PNR019"].status == "EXPIRED"
    assert engine.pnrs["PNR021"].status == "BOOKED"
    assert engine.pnrs["PNR025"].status == "REJECTED"
    assert engine.pnrs["PNR017"].group_booking is True
    assert all(passenger.fare.group_discount > 0 for passenger in engine.pnrs["PNR017"].passengers if passenger.charged_type == "CHD")
    assert engine.pnrs["PNR018"].passengers[1].seat == "NONE"
    assert engine.pnrs["PNR018"].passengers[2].prepaid_bag_kg == 0
    assert engine.pnrs["PNR021"].passengers[0].seat == "NONE"
    infant = engine.pnrs["PNR021"].passengers[1]
    assert infant.fare.total == 1500 and infant.fare.udf == 0
    assert engine.pnrs["PNR007"].passengers[0].prepaid_bag_kg == 0
    assert next(event for event in engine.events if event.pnr == "PNR003" and event.command == "CHANGE").fare_difference == 0
    assert next(event for event in engine.events if event.pnr == "PNR007" and event.command == "CHANGE").forfeited_amount == 9000

