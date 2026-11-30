import os
import sys
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import netiso_audio
import netiso_player as player

OUTPUTS = ([("", 14), ("Haut-parleurs", 13), ("Casque USB", 12)], "Haut-parleurs")


class ChoiceTests(unittest.TestCase):
    def test_the_remembered_device_is_used_when_it_is_still_there(self):
        self.assertEqual(player.choose_output("Casque USB", OUTPUTS), (12, "Casque USB", False))

    def test_an_unplugged_device_falls_back_to_the_default_and_says_so(self):
        self.assertEqual(player.choose_output("Casque Bluetooth", OUTPUTS), (14, "Haut-parleurs", True))

    def test_no_choice_is_the_windows_default_without_a_fallback_flag(self):
        self.assertEqual(player.choose_output("", OUTPUTS), (14, "Haut-parleurs", False))

    def test_the_device_list_is_read_again_unless_a_stream_is_open(self):
        sd = mock.Mock()
        with mock.patch.object(player, "_open_sinks", 0):
            player._refresh(sd)
        sd._terminate.assert_called_once_with()
        sd._initialize.assert_called_once_with()
        sd.reset_mock()
        with mock.patch.object(player, "_open_sinks", 1):
            player._refresh(sd)
        sd._terminate.assert_not_called()
        sd._initialize.assert_not_called()

    def test_two_outputs_with_one_name_are_both_listed(self):
        sd = mock.Mock()
        sd.query_hostapis.side_effect = lambda i=None: [{"name": "MME"}, {"name": "Windows WASAPI"}] if i is None else {"default_output_device": 2}
        devices = [{"name": "Haut-parleurs", "hostapi": 1, "max_output_channels": 2},
                   {"name": "Ecran", "hostapi": 1, "max_output_channels": 2},
                   {"name": "Haut-parleurs", "hostapi": 1, "max_output_channels": 2}]
        sd.query_devices.side_effect = lambda i=None: devices if i is None else devices[i]
        with mock.patch.object(player, "_sd", return_value=sd), mock.patch.object(player, "_refresh"):
            outputs, default_name = player.list_outputs()
        self.assertEqual(outputs, [("", 2), ("Haut-parleurs", 0), ("Ecran", 1), ("Haut-parleurs (2)", 2)])
        self.assertEqual(default_name, "Haut-parleurs (2)")

    def test_the_two_latency_profiles(self):
        self.assertEqual(player.LATENCY_PROFILES, {"low": (3, 8, "low"), "normal": (5, 14, "high")})
        self.assertLess(player.LATENCY_PROFILES["low"][0], player.LATENCY_PROFILES["normal"][0])


def open_sink(*args, **kwargs):
    try:
        return player.PortAudioSink(*args, **kwargs)
    except player.PlayerError:
        raise unittest.SkipTest("no WASAPI output on this machine")


class SinkTests(unittest.TestCase):
    def test_a_real_time_feed_of_silence_never_runs_dry_and_keeps_the_queue_short(self):
        sink = open_sink("", "low")
        self.addCleanup(sink.close)
        silence = bytes(player.FRAME_BYTES)
        period = player.FRAME_MS / 1000
        start = time.perf_counter()
        queued = []
        for n in range(1, 300):   # 1.6 s at the console's pace
            sink.write(silence)
            queued.append(sink.queued_ms())
            time.sleep(max(0.0, start + n * period - time.perf_counter()))
        self.assertEqual(sink.underruns, 0)
        self.assertLessEqual(max(queued), player.LATENCY_PROFILES["low"][1] * player.FRAME_MS + 1)
        self.assertGreater(sink.callbacks, 50)
        self.assertGreater(sink.device_latency, 0)

    def test_a_burst_beyond_the_limit_drops_the_oldest_sound(self):
        sink = open_sink("", "low")
        self.addCleanup(sink.close)
        results = [sink.write(bytes(player.FRAME_BYTES)) for _ in range(40)]
        self.assertIn(False, results)
        self.assertGreater(sink.dropped, 0)
        self.assertLessEqual(sink.queued_ms(), player.LATENCY_PROFILES["low"][1] * player.FRAME_MS + 1)

    def test_an_unknown_device_opens_the_default_and_reports_it_once(self):
        events = []
        sink = open_sink("Casque qui n'existe pas", "normal", lambda kind, text: events.append(kind))
        self.addCleanup(sink.close)
        self.assertEqual(events, ["fallback"])

    def test_without_portaudio_the_old_output_is_used_and_the_log_is_told(self):
        events = []
        with mock.patch.object(player, "_sd", side_effect=player.PlayerError("missing")):
            try:
                sink = player.make_sink("", "low", lambda kind, text: events.append(kind))
            except netiso_audio.AudioError:
                self.skipTest("no waveOut output either")
        self.addCleanup(sink.close)
        self.assertIsInstance(sink, netiso_audio.WinmmSink)
        self.assertEqual(events, ["fallback_api"])


if __name__ == "__main__":
    unittest.main()
