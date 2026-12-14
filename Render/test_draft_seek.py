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


if __name__=="__main__":
    check_cut_pattern()
