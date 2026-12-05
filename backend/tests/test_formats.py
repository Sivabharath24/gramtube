from app.ytdlp_service import build_audio_options, clean_video_formats


def test_clean_video_formats_prefers_mp4_h264_and_marks_badges():
    raw_info = {
        "duration": 120,
        "formats": [
            {"format_id": "sb0", "ext": "mhtml", "vcodec": "none", "acodec": "none"},
            {"format_id": "140", "ext": "m4a", "vcodec": "none", "acodec": "mp4a.40.2", "filesize": 1_920_000},
            {
                "format_id": "137",
                "ext": "mp4",
                "height": 1080,
                "fps": 30,
                "vcodec": "avc1.640028",
                "acodec": "none",
                "filesize": 20_000_000,
                "tbr": 1500,
            },
            {
                "format_id": "248",
                "ext": "webm",
                "height": 1080,
                "fps": 30,
                "vcodec": "vp9",
                "acodec": "none",
                "filesize": 18_000_000,
                "tbr": 1300,
            },
            {
                "format_id": "337",
                "ext": "webm",
                "height": 2160,
                "fps": 60,
                "vcodec": "vp09.02.51.10",
                "acodec": "none",
                "dynamic_range": "HDR10",
                "filesize": 95_000_000,
                "tbr": 6500,
            },
        ],
    }

    cleaned = clean_video_formats(raw_info)
    assert len(cleaned) == 3
    assert cleaned[0].quality == "2160p"
    assert cleaned[0].is_hdr is True
    assert cleaned[0].codec_badge == "VP9"

    # At 1080p, MP4 H.264 is sorted before WebM VP9 and marked recommended
    assert cleaned[1].quality == "1080p"
    assert cleaned[1].ext == "mp4"
    assert cleaned[1].codec_badge == "H.264"
    assert cleaned[1].recommended is True
    assert cleaned[1].filesize_mb is not None

    assert cleaned[2].quality == "1080p"
    assert cleaned[2].ext == "webm"
    assert cleaned[2].codec_badge == "VP9"


def test_build_audio_options():
    opts = build_audio_options(duration=180)
    ids = [o.id for o in opts]
    assert ids == ["mp3-320", "mp3-192", "mp3-128", "m4a", "opus"]
    assert all(o.filesize_mb and o.filesize_mb > 0 for o in opts)


def test_clean_video_formats_filters_mhtml_and_audio_only():
    raw_info = {
        "duration": 60,
        "formats": [
            {"format_id": "sb1", "ext": "mhtml", "vcodec": "none", "acodec": "none", "height": 180},
            {"format_id": "251", "ext": "webm", "vcodec": "none", "acodec": "opus", "abr": 160},
            {
                "format_id": "22",
                "ext": "mp4",
                "height": 720,
                "fps": 30,
                "vcodec": "avc1.64001F",
                "acodec": "mp4a.40.2",
                "filesize": 12_000_000,
            },
        ],
    }
    cleaned = clean_video_formats(raw_info)
    assert len(cleaned) == 1
    assert cleaned[0].quality == "720p"
    assert cleaned[0].needs_merge is False
    assert cleaned[0].recommended is True
