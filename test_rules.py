from rules import SAMPLE, analyse, index, query
r = analyse(SAMPLE); db = index(r["frames"])
def has(t): return any(t in a["alert"] for a in r["alerts"])
def test_truck_logged(): assert any(f["zone"] == "garage" for f in query(db, "truck"))
def test_midnight(): assert any(a["time"] == "00:01" for a in r["alerts"])
def test_loitering(): assert has("loitering")
def test_second_entry(): assert r["entries"]["blue Ford F150"] == 2
def test_negation(): assert "person" not in query(db, start="00:20", end="00:20")[0]["objects"]
def test_quiet_day(): assert not analyse("14:00 | garage | 30 | Woman walking to the car")["alerts"]
def test_smoke(): assert has("Smoke")
def test_bad_line(): assert len(analyse("hello")["bad"]) == 1
def test_query(): assert len(query(db, "trucks")) == 4
def test_plurals(): assert analyse("01:00 | fence | 30 | Two men climbing")["frames"][0]["objects"] == "person"