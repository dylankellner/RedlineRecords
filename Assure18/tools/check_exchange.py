"""Runs a full auditor <-> department exchange between two throwaway Assure18 servers.

    python3 tools/check_exchange.py

Uses made-up data in temporary folders, which are deleted afterwards.
"""
import io
import json
import zipfile

from testkit import Server  # noqa: E402


def main():
    servers = Server(8031), Server(8032)
    try:
        auditor, department = servers[0].client(), servers[1].client()
        auditor.signup("sam@example.com", "Sam Example", "Example Assurance", "external")
        department.signup("alex@example.gov.au", "Alex Example", "Department of Example Services")
        # Auditor sets up an engagement and two requests.
        engagement = auditor.call("POST", "/api/engagement")["id"]
        auditor.put("aud:engagement", {"id": engagement, "client": "Department of Example Services", "auditor": "Sam Example"})
        auditor.put("aud:req:r1", {"ref": "RFI-001", "title": "Statement of Applicability", "evidenceId": "soa",
                                   "area": "Risk", "clauses": ["6.1.3"], "due": "2027-02-01", "priority": "High", "status": "Draft"})
        auditor.put("aud:req:r2", {"ref": "RFI-002", "title": "Firewall rule review for Q3", "evidenceId": None,
                                   "area": "ICT operations", "clauses": ["A.8.20"], "due": "2027-02-01", "status": "Draft"})
        pack = auditor.call("POST", "/api/exchange/requests", raw=True)
        assert {r["status"] for k, r in auditor.records().items() if k.startswith("aud:req:")} == {"Sent"}

        # Department imports the requests, provides a file and a note, and sends a response.
        result = department.call("POST", "/api/exchange/import-requests", pack)
        assert result["added"] == 2, result
        records = department.records()
        assert records["areq:r1"]["status"] == "New" and records["req:soa"]["status"] == "Requested"
        department.call("POST", "/api/upload?evidence=soa&name=soa.txt&classification=OFFICIAL&type=4&dated=2026-11-01",
                        b"made-up statement of applicability")
        department.call("POST", "/api/upload?evidence=areq:r2&name=fw.txt&classification=SENSITIVE&type=1",
                        b"made-up firewall review")
        department.put("areq:r1", {**records["areq:r1"], "status": "Ready to send", "response": "Signed SoA attached."})
        department.put("areq:r2", {**records["areq:r2"], "status": "Ready to send"})
        response = department.call("POST", "/api/exchange/response", raw=True)
        names = zipfile.ZipFile(io.BytesIO(response)).namelist()
        assert "manifest.json" in names and len([n for n in names if n.startswith("files/")]) == 2, names

        # A tampered pack is refused file by file.
        tampered = io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(response)) as src, zipfile.ZipFile(tampered, "w") as dst:
            for info in src.infolist():
                data = src.read(info)
                dst.writestr(info, b"altered" if info.filename.startswith("files/") and b"firewall" in data else data)

        # Auditor imports the response, reviews, and sends feedback.
        bad = auditor.call("POST", "/api/exchange/import-response", tampered.getvalue())
        assert any("fingerprint" in p for p in bad["problems"]), bad
        good = auditor.call("POST", "/api/exchange/import-response", response)
        assert good["updated"] == 2 and good["files"] == 1, good  # the SoA arrived in the first import
        state = auditor.call("GET", "/api/state")
        assert len([f for f in state["files"] if f["evidence_id"].startswith("aud:req:")]) == 2
        r1, r2 = state["records"]["aud:req:r1"], state["records"]["aud:req:r2"]
        auditor.put("aud:req:r1", {**r1, "verdict": "Meets", "reviewedOn": "2027-02-03"})
        auditor.put("aud:req:r2", {**r2, "verdict": "Does not meet", "reason": "Wrong period",
                                   "comment": "Covers Q2, not Q3.", "needed": "The Q3 review record.", "reviewedOn": "2027-02-03"})
        feedback = auditor.call("POST", "/api/exchange/feedback", raw=True)
        records = auditor.records()
        assert records["aud:req:r1"]["status"] == "Closed" and records["aud:req:r2"]["status"] == "Returned"

        # Department receives the feedback.
        result = department.call("POST", "/api/exchange/import-feedback", feedback)
        assert result == {"accepted": 1, "returned": 1}, result
        records = department.records()
        assert records["areq:r2"]["status"] == "Returned" and records["areq:r2"]["feedback"][-1]["reason"] == "Wrong period"

        # Packs from another engagement are refused.
        other = json.loads(feedback)
        other["engagementId"] = "someone-else"
        department.call("POST", "/api/exchange/import-feedback", json.dumps(other).encode(), expect=400)

        log = department.call("GET", "/api/log")
        assert any(row["actor"] == "Alex Example" for row in log), "activity history has no names"
        print("Exchange: requests, response (with tamper check), feedback and engagement check all passed")
    finally:
        for server in servers:
            server.stop()


if __name__ == "__main__":
    main()
