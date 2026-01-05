from sdk import XRay


class DummySender:
    def __init__(self):
        self.sent = []

    def send_trace(self, trace_dict):
        self.sent.append(trace_dict)
        return True


def test_full_flow_with_dummy_sender(monkeypatch):
    xray = XRay(api_url="http://localhost:8000")

    # Monkeypatch the sender on this instance so we don't hit a real backend.
    dummy = DummySender()
    xray.sender = dummy

    with xray.trace("test_pipeline", input_data={"x": 1}) as trace:
        with trace.step("step1") as step:
            step.log_artifact("custom", {"result": 42})
        trace.set_output({"done": True})

    assert len(dummy.sent) == 1
    sent_trace = dummy.sent[0]
    assert sent_trace["pipeline_name"] == "test_pipeline"
    assert sent_trace["input"]["x"] == 1
    assert sent_trace["output"]["done"] is True
    assert len(sent_trace["steps"]) == 1
    assert sent_trace["steps"][0]["artifacts"][0]["data"]["result"] == 42


