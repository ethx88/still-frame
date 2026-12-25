"""The draft decoder budget never changes masks, manual exports or unsupported sources."""
import unittest
from unittest.mock import patch
from render import draft_decoder_threads


def screen(**kwargs):
    return {"codec_name": "h264", "width": 3840, "height": 2160, "avg_frame_rate": "60000/1001", **kwargs}


class DecoderBudget(unittest.TestCase):
    def budget(self, src=None, *, draft=True, masked=False):
        return draft_decoder_threads(screen() if src is None else src,
                                     preview_draft=draft, has_masks=masked)

    @patch.dict("os.environ", {"STILLFRAME_LIMIT_DRAFT_DECODER": "1"})
    def test_measured_geometry_and_cadence(self):
        self.assertEqual(self.budget(), 4)
        self.assertEqual(self.budget(screen(width=3840, height=2160, avg_frame_rate="60/1")), 4)
        self.assertEqual(self.budget(screen(width=2160, height=3840)), 4)
        self.assertEqual(self.budget(screen(width=1920, height=1080)), 0)
        self.assertEqual(self.budget(screen(avg_frame_rate="2997/100")), 0)
        self.assertEqual(self.budget(screen(avg_frame_rate="0/0")), 0)
        self.assertEqual(self.budget(screen(avg_frame_rate="49999/1000")), 0)
        self.assertEqual(self.budget(screen(avg_frame_rate="50/1")), 4)
        self.assertEqual(self.budget(screen(codec_name="hevc")), 0)
        self.assertEqual(self.budget(screen(tags={"rotate":"90"})), 0)

    @patch.dict("os.environ", {"STILLFRAME_LIMIT_DRAFT_DECODER": "1"})
    def test_exact_average_thirty_only_additional_scope(self):
        for rate in ("30/1", "30000/1000"):
            self.assertEqual(self.budget(screen(avg_frame_rate=rate)), 4)
            self.assertEqual(self.budget(screen(avg_frame_rate=rate,width=2160,height=3840)), 4)
            self.assertEqual(self.budget(screen(avg_frame_rate=rate,width=1920,height=1080)), 0)
            self.assertEqual(self.budget(screen(avg_frame_rate=rate),masked=True), 0)
            self.assertEqual(self.budget(screen(avg_frame_rate=rate),draft=False), 0)
            self.assertEqual(self.budget(screen(avg_frame_rate=rate,codec_name="hevc")), 0)
            self.assertEqual(self.budget(screen(avg_frame_rate=rate,tags={"rotate":"90"})), 0)
        for rate in ("2997/100", "29999/1000", "30001/1000", "40/1", "49/1", "0/0", "invalid"):
            self.assertEqual(self.budget(screen(avg_frame_rate=rate)), 0)

    @patch.dict("os.environ", {"STILLFRAME_LIMIT_DRAFT_DECODER": "1"})
    def test_exact_average_30000_over_1001_only_additional_scope(self):
        for rate in ("30000/1001", "60000/2002"):
            src = screen(avg_frame_rate=rate)
            self.assertEqual(self.budget(src), 4)
            self.assertEqual(self.budget(screen(avg_frame_rate=rate,width=2160,height=3840)), 4)
            self.assertEqual(self.budget(screen(avg_frame_rate=rate,width=1920,height=1080)), 0)
            self.assertEqual(self.budget(src,masked=True), 0)
            self.assertEqual(self.budget(src,draft=False), 0)
            self.assertEqual(self.budget(screen(avg_frame_rate=rate,codec_name="hevc")), 0)
            self.assertEqual(self.budget(screen(avg_frame_rate=rate,tags={"rotate":"90"})), 0)
            with patch.dict("os.environ", {"STILLFRAME_LIMIT_DRAFT_DECODER": "0"}):
                self.assertEqual(self.budget(src), 0)
        for rate in ("2997/100", "2997003/100000", "30001/1001", "29999/1001"):
            self.assertEqual(self.budget(screen(avg_frame_rate=rate)), 0)

    @patch.dict("os.environ", {"STILLFRAME_LIMIT_DRAFT_DECODER": "1"})
    def test_exact_4k_hevc_sixty_main_only(self):
        src = screen(codec_name="hevc", avg_frame_rate="60/1", profile="Main", pix_fmt="yuv420p",
                     coded_width=3840, coded_height=2160)
        self.assertEqual(self.budget(src), 4)
        self.assertEqual(self.budget({**src, "avg_frame_rate": "120/2"}), 4)
        self.assertEqual(self.budget(src, draft=False), 0)
        self.assertEqual(self.budget(src, masked=True), 0)
        for override in ({"width": 1920, "height": 1080}, {"width": 2160, "height": 3840},
                         {"width": 4096}, {"coded_width": 4096}, {"coded_height": None},
                         {"avg_frame_rate": "60000/1001"}, {"avg_frame_rate": "30000/1001"},
                         {"avg_frame_rate": "30/1"}, {"avg_frame_rate": "120/1"},
                         {"avg_frame_rate": "59999/1000"}, {"avg_frame_rate": "0/0"},
                         {"avg_frame_rate": "invalid"}, {"profile": None}, {"profile": "Rext"},
                         {"profile": "Main 10", "pix_fmt": "yuv420p10le"},
                         {"profile": "Main 10"}, {"pix_fmt": "yuv420p10le"},
                         {"pix_fmt": "yuv444p"}, {"pix_fmt": None}, {"tags": {"rotate": "90"}},
                         {"side_data_list": [{"side_data_type": "Display Matrix", "rotation": 90}]}):
            self.assertEqual(self.budget({**src, **override}), 0, override)
        with patch.dict("os.environ", {"STILLFRAME_LIMIT_DRAFT_DECODER": "0"}):
            self.assertEqual(self.budget(src), 0)

    @patch.dict("os.environ", {"STILLFRAME_LIMIT_DRAFT_DECODER": "1"})
    def test_other_routes(self):
        self.assertEqual(self.budget(masked=True), 0)
        self.assertEqual(self.budget(draft=False), 0)
        self.assertEqual(self.budget({}), 0)

    @patch.dict("os.environ", {"STILLFRAME_LIMIT_DRAFT_DECODER": "0"})
    def test_opt_out(self):
        self.assertEqual(self.budget(), 0)


if __name__ == "__main__":
    unittest.main()
