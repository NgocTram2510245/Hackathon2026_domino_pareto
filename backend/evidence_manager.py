"""Per-scan evidence IDs for observations and registry citations."""


class EvidenceBook:
    def __init__(self):
        self.records = []
        self.counts = {}

    def add(self, prefix, source, field, value, **metadata):
        record = dict(source=source, field=field, value=value, **metadata)
        for existing in self.records:
            if existing == dict(id=existing["id"], **record):
                return existing["id"]
        self.counts[prefix] = self.counts.get(prefix, 0) + 1
        key = f"{prefix}_{self.counts[prefix]:02}"
        self.records.append(dict(id=key, **record))
        return key

    def citation(self, source, value):
        data = source.model_dump(mode="json")
        data["registry_id"] = data.pop("id")
        return self.add("KB", "KNOWLEDGE_BASE", source.scope, value, **data)
