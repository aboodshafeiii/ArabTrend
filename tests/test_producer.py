"""Fast producer checks that do not need a running Kafka server."""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("arabtrend_producer", ROOT / "producer" / "kafka_producer.py")


class ProducerTests(unittest.TestCase):
    def test_replay_one_real_shape_record(self):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "part-00000.json"
            file.write_text(json.dumps({"post_id": "1", "text": "مرحبا", "hashtags": ["فلسطين"],
                                       "timestamp_source": "simulated", "source_dataset": "WASM"}), encoding="utf-8")
            producer = MagicMock()
            with patch.dict("sys.modules", {"kafka": MagicMock(), "dotenv": MagicMock()}):
                module = importlib.util.module_from_spec(SPEC)
                SPEC.loader.exec_module(module)
                with patch.object(module, "KafkaProducer", return_value=producer):
                    module.send(file, rate=1000, brokers="localhost:19092", topic="arabtrend-posts", limit=1)
            sent = producer.send.call_args.kwargs["value"]
            self.assertEqual(sent["post_id"], "1")
            self.assertTrue(sent["event_time"].endswith("Z"))
            self.assertEqual(sent["hashtags"], ["فلسطين"])


if __name__ == "__main__":
    unittest.main()
