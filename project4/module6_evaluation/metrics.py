"""Local-only Prometheus instrumentation; never log questions, source text or tokens."""
from prometheus_client import CollectorRegistry, Counter, Histogram, generate_latest

class Metrics:
    def __init__(self):
        self.registry = CollectorRegistry()
        self.requests = Counter("p4_http_requests", "Completed requests", ["method", "status"],
                                registry=self.registry)
        self.latency = Histogram("p4_http_seconds", "Request latency", registry=self.registry)
        self.retrieved = Histogram("p4_retrieved_chunks", "Chunks per question", registry=self.registry)
        self.answers = Counter("p4_answers", "Answers by outcome", ["outcome"], registry=self.registry)
        self.tokens = Counter("p4_model_tokens", "Reported local model tokens", registry=self.registry)
        self.documents = Counter("p4_documents", "Document operations", ["action"], registry=self.registry)

    def render(self):
        return generate_latest(self.registry)
