"""Checks linked workspaces: an auditor and a department on the same server, sending straight to each other.

    python3 tools/check_links.py

Uses made-up data in a temporary folder, which is deleted afterwards.
"""
from testkit import PASSWORD, Server, code

failures = []


def check(name, ok):
    print(("ok    " if ok else "FAIL  ") + name)
    if not ok:
        failures.append(name)


def main():
    server = Server(8047)
    try:
        sam, alex, blair = server.client(), server.client(), server.client()
        sam.signup("sam@example.com", "Sam Example", "Example Assurance", "external")
        alex.signup("alex@example.gov.au", "Alex Example", "Department of Example Services")
        blair.signup("blair@example.gov.au", "Blair Example", "Department of Other Things")

        # Not linked yet
        check("nothing linked at first", sam.call("GET", "/api/state")["link"] is None)
        check("can't send directly before linking", sam.call("POST", "/api/link/send/requests", expect=409))
        check("a code needs an engagement", sam.call("POST", "/api/link/code", expect=400))
        engagement = sam.call("POST", "/api/engagement")["id"]
        sam.put("aud:engagement", {"id": engagement, "client": "Department of Example Services", "auditor": "Sam Example"})
        sam.put("aud:req:r1", {"ref": "RFI-001", "title": "Statement of Applicability", "evidenceId": "soa", "due": "2027-02-01", "status": "Draft"})
        sam.put("aud:req:r2", {"ref": "RFI-002", "title": "Firewall rule review", "evidenceId": None, "due": "2027-02-01", "status": "Draft"})
        check("departments can't create codes", alex.call("POST", "/api/link/code", expect=403))

        first = sam.call("POST", "/api/link/code")["code"]
        state = sam.call("GET", "/api/state")
        check("a waiting code is shown without the code itself", state["linkCode"] and first not in str(state))
        code_value = sam.call("POST", "/api/link/code")["code"]
        check("a new code replaces the old one", alex.call("POST", "/api/link/accept", {"code": first}, expect=400))
        check("auditors can't accept codes", sam.call("POST", "/api/link/accept", {"code": code_value}, expect=403))

        # A member of the department can't link; the owner can.
        invite = alex.call("POST", "/api/people/invite", {"email": "casey@example.gov.au", "role": "member"})["link"].split("#", 1)[1]
        casey = server.client()
        casey.call("POST", "/auth/join", {"token": invite, "name": "Casey Example", "password": PASSWORD})
        casey.call("POST", "/auth/enrol", {"code": code(casey.call("GET", "/auth/enrol")["secret"])})
        check("members can't link", casey.call("POST", "/api/link/accept", {"code": code_value}, expect=403))
        link = alex.call("POST", "/api/link/accept", {"code": code_value.lower().replace("-", " ")})
        check("the owner links with the code, typed any way", link["partner"] == "Example Assurance")
        check("the link shows on both sides", sam.call("GET", "/api/state")["link"]["partner"] == "Department of Example Services")
        check("no workspace ids are exposed", "partner_id" not in str(sam.call("GET", "/api/state")["link"]))
        check("a code works once", blair.call("POST", "/api/link/accept", {"code": code_value}, expect=400))
        check("a linked auditor can't make more codes", sam.call("POST", "/api/link/code", expect=409))

        # Requests go straight across.
        sent = sam.call("POST", "/api/link/send/requests")
        records = alex.records()
        check("requests arrive in the department", sent["added"] == 2 and records["areq:r1"]["status"] == "New")
        check("evidence linked to the request is marked requested", records["req:soa"]["status"] == "Requested")
        check("the auditor's requests are marked sent", {r["status"] for k, r in sam.records().items() if k.startswith("aud:req:")} == {"Sent"})
        check("a department can't send requests", alex.call("POST", "/api/link/send/requests", expect=400))
        check("an auditor can't send a response", sam.call("POST", "/api/link/send/response", expect=400))
        check("other departments see nothing", not any(k.startswith("areq:") for k in blair.records()))

        # The department responds, only with what's ready.
        alex.call("POST", "/api/upload?evidence=soa&name=soa.txt&classification=OFFICIAL", b"made-up statement of applicability")
        alex.call("POST", "/api/upload?evidence=areq:r2&name=fw.txt&classification=SENSITIVE", b"made-up firewall review")
        alex.call("POST", "/api/upload?evidence=isms-scope&name=unrelated.txt&classification=OFFICIAL", b"not asked for")
        check("nothing ready means nothing sent", alex.call("POST", "/api/link/send/response", expect=400))
        alex.put("areq:r1", {**records["areq:r1"], "status": "Ready to send", "response": "Signed SoA attached."})
        sent = casey.call("POST", "/api/link/send/response")
        check("a member can send the response", sent["updated"] == 1 and sent["files"] == 1)
        auditor_state = sam.call("GET", "/api/state")
        names = {f["name"] for f in auditor_state["files"]}
        check("only the ready request's files arrive", names == {"soa.txt"})
        check("the response arrives with its note", auditor_state["records"]["aud:req:r1"]["status"] == "Received"
              and auditor_state["records"]["aud:req:r1"]["deptNote"] == "Signed SoA attached.")
        check("the request not ready stays behind", auditor_state["records"]["aud:req:r2"]["status"] == "Sent")
        check("the department's copy is marked sent", alex.records()["areq:r1"]["status"] == "Sent")

        # Feedback goes back.
        r1 = auditor_state["records"]["aud:req:r1"]
        sam.put("aud:req:r1", {**r1, "verdict": "Meets", "reviewedOn": "2026-12-15"})
        sent = sam.call("POST", "/api/link/send/feedback")
        check("feedback arrives", sent["accepted"] == 1 and alex.records()["areq:r1"]["status"] == "Accepted by auditor")

        # Both activity histories record it.
        log_text = str(alex.call("GET", "/api/log"))
        check("the department's history records the link and deliveries", "linked" in log_text and "receive requests (linked)" in log_text)
        check("the auditor's history records them", "receive response (linked)" in str(sam.call("GET", "/api/log")))

        # Unlinking
        check("members can't unlink", casey.call("DELETE", "/api/link", expect=403))
        alex.call("DELETE", "/api/link")
        check("unlinking ends it on both sides", sam.call("GET", "/api/state")["link"] is None and alex.call("GET", "/api/state")["link"] is None)
        check("sending after unlinking is refused", sam.call("POST", "/api/link/send/feedback", expect=409))
        check("what was sent stays", "areq:r1" in alex.records() and "soa.txt" in {f["name"] for f in sam.call("GET", "/api/state")["files"]})

        # Demos only link to demos.
        demo = server.client()
        demo.call("POST", "/auth/demo", {"kind": "auditor"})
        demo_code = demo.call("POST", "/api/link/code")["code"]
        check("a real department can't link to a demo", blair.call("POST", "/api/link/accept", {"code": demo_code}, expect=403))
        demo_dept = server.client()
        demo_dept.call("POST", "/auth/demo", {"kind": "department"})
        check("two demos can link", demo_dept.call("POST", "/api/link/accept", {"code": demo_code})["partner"])
        demo.call("POST", "/auth/signout", expect=None)
        check("ending a demo removes its link", demo_dept.call("GET", "/api/state")["link"] is None)

        # Throttling
        for _ in range(10):
            blair.call("POST", "/api/link/accept", {"code": "WRONG-WRONG-WRONG-WRONG"}, expect=None)
        check("guessing codes is throttled", blair.call("POST", "/api/link/accept", {"code": "WRONG"}, expect=429))
    finally:
        server.stop()
    print(f"Links: {'all checks passed' if not failures else str(len(failures)) + ' FAILED'}")
    raise SystemExit(1 if failures else 0)


if __name__ == "__main__":
    main()
