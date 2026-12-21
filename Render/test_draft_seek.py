"""Boundary regression for the light/heavy draft routing gate."""

def check_cut_pattern():
    from draft_seek import eligible_cut_pattern
    def allowed(n, first, w=1920, h=1080, avg="60000/1001"):
        return eligible_cut_pattern(n, first, {"width":w, "height":h, "avg_frame_rate":avg})
    assert allowed(1,20,320,180,None) and not allowed(1,19.999999)
    assert not allowed(0,40) and not allowed(9,40)
    assert not allowed(2,39.999999) and allowed(2,40)
    assert allowed(8,40,1080,1920)  # upright portrait geometry
    assert not allowed(2,80,640,360) and not allowed(2,80,1280,720)
    assert allowed(2,40,1920,1080,"30/1")
    assert not allowed(2,40,1920,1080,"29970/1000") and allowed(2,40,1920,1080,"30000/1001")
    assert not allowed(2,40,1920,1080,"0/0") and not allowed(2,40,1920,1080,None)
    assert not eligible_cut_pattern(2,40,{"width":1920,"height":1080})
    print("Multi-draft gate boundaries pass.",flush=True)


def check_touching_motion_splits():
    from motion import Cut
    from render import draft_seek_cut_count

    raw_eight = [Cut(45 + i*.5, 45 + i*.5 + .25, 1, i*.25) for i in range(8)]
    touching = [Cut(45, 45.10, 1, 0), Cut(45.10, 45.25, 1, .10), *raw_eight[1:]]
    real_gap = [touching[0], Cut(45.101, 45.25, 1, .10), *raw_eight[1:]]
    only_one = [Cut(45 + i/8, 45 + (i+1)/8, 1, i/8) for i in range(9)]
    mixed_rate = [touching[0], Cut(45.10, 45.25, 2, .10), *raw_eight[1:]]
    def count(cuts=touching, fps=60, assets=None, style=None, zooms=(), subtitles=()):
        if assets is None:
            assets = {"screen": None}
        return draft_seek_cut_count(cuts, fps, assets, style or {}, zooms, subtitles)
    assert count(raw_eight) == 8 and count() == 8
    assert count(real_gap) == count(only_one) == count(mixed_rate) == 9
    assert count(fps=30) == count(fps=24) == 9
    assert count(assets={"screen": None, "camera": None}) == 9
    assert count(assets={"screen": None, "mic": None}) == 9
    assert count(zooms=[object()]) == count(subtitles=[object()]) == 9
    events = {"screen": None, "events": None}
    assert count(assets=events) == count(assets=events, style={"showCursor": False}) == 9
    assert count(assets=events, style={"showCursor": False, "showClicks": False}) == 8
    print("Late Motion Draft split classification passes.", flush=True)


if __name__=="__main__":
    check_cut_pattern()
    check_touching_motion_splits()
