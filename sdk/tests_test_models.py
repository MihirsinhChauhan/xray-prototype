from datetime import datetime

from sdk.models import Artifact, Step, Trace


def test_trace_creation_defaults():
    trace = Trace(pipeline_name="test_pipeline")

    assert trace.pipeline_name == "test_pipeline"
    assert trace.status == "success"
    assert isinstance(trace.started_at, datetime)
    assert trace.ended_at is None
    assert trace.steps == []


def test_step_and_artifact_serialization():
    artifact = Artifact(type="custom", data={"key": "value"})
    step = Step(name="filtering", artifacts=[artifact])
    trace = Trace(pipeline_name="test", input_data={"x": 1}, steps=[step])

    trace_dict = trace.to_dict()

    assert trace_dict["pipeline_name"] == "test"
    assert trace_dict["input"]["x"] == 1
    assert len(trace_dict["steps"]) == 1

    step_dict = trace_dict["steps"][0]
    assert step_dict["name"] == "filtering"
    assert len(step_dict["artifacts"]) == 1
    assert step_dict["artifacts"][0]["type"] == "custom"


