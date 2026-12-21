"""Exercise limited roles with synthetic data."""
from testkit import Server, PASSWORD, code

server = Server(8064)
try:
    owner = server.client()
    owner.signup("owner@example.org", "Project Owner", "Synthetic Department")
    for role in ("contributor", "executive"):
        token = owner.call("POST", "/api/people/invite", {"email": role+"@example.org", "role": role})["link"].split("#")[1]
        client = server.client()
        client.call("POST", "/auth/join", {"token": token, "name": "Test Person", "password": PASSWORD})
        client.call("POST", "/auth/enrol", {"code": code(client.call("GET", "/auth/enrol")["secret"])})
        state = client.call("GET", "/api/state")
        assert state["me"]["role"] == role and not state["records"] and not state["files"] and not state["tasks"]
        client.call("GET", "/api/people", expect=403)
        client.call("PUT", "/api/record", {"key":"req:policy","value":{}}, expect=403)
        upload = "/api/upload?evidence=policy&name=sample.txt&classification=OFFICIAL"
        if role == "executive":
            assert state["metrics"]["Collected"] == 1
            client.call("POST", upload, b"test", expect=403)
        else:
            client.call("POST", upload, b"test", expect=400)
            owner.put("req:policy", {"contributorId":state["me"]["id"], "notes":"internal"})
            tasks = client.call("GET", "/api/state")["tasks"]
            assert len(tasks)==1 and "notes" not in tasks[0]
            client.call("POST", upload, b"test")
            assert owner.records()["req:policy"]["status"] == "Received"
            owner.put("req:policy", {"status":"Received"})
            client.call("POST", upload, b"test", expect=400)
    print("Limited role checks passed")
finally:
    server.stop()
