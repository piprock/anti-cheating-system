import pytest
from django.urls import reverse
from main.services import GazeService

@pytest.fixture
def gaze_service():
    return GazeService()

@pytest.mark.django_db
def test_gaze_page_get(client):
    url = reverse('gaze')
    response = client.get(url)
    assert response.status_code == 200
    assert "main/gaze.html" in [t.name for t in response.templates]
    assert "Моніторинг та налаштування погляду" in response.content.decode('utf-8')

@pytest.mark.django_db
def test_gaze_reset_post(client, gaze_service):
    sid = "test_reset_sid"
    gaze_service.init_session(sid)
    gaze_service.increment_frame(sid, not_looking=True)
    assert gaze_service.get_session(sid)['frames'] == 1

    url = reverse('gaze_reset', kwargs={'sid': sid})
    response = client.post(url)
    assert response.status_code == 200
    data = response.json()
    assert data.get('ok') is True
    assert data.get('stats', {}).get('frames') == 0

@pytest.mark.django_db
def test_gaze_reset_method_not_allowed(client):
    url = reverse('gaze_reset', kwargs={'sid': 'sid_any'})
    response = client.get(url)
    assert response.status_code == 405

@pytest.mark.django_db
def test_adaptive_threshold_illumination_scaling():
    import numpy as np
    from main.gaze import adaptive_threshold_from_eye
    
    # Simulate bright eye (values 140-240)
    bright_eye = np.full((30, 40), 200, dtype=np.uint8)
    bright_eye[10:20, 15:25] = 110  # iris
    
    # Simulate dark eye (values 30-100)
    dark_eye = np.full((30, 40), 80, dtype=np.uint8)
    dark_eye[10:20, 15:25] = 30  # iris
    
    bright_t = adaptive_threshold_from_eye(bright_eye)
    dark_t = adaptive_threshold_from_eye(dark_eye)
    
    assert bright_t > dark_t
    assert dark_t < 100
    assert bright_t > 120

@pytest.mark.django_db
def test_gaze_frame_auto_threshold_mode(client):
    import cv2
    import numpy as np
    
    # Create synthetic frame with dummy face
    frame = np.zeros((360, 640, 3), dtype=np.uint8)
    _, buf = cv2.imencode('.jpg', frame)
    
    url = reverse('gaze_frame') + "?sid=test_auto_sid&manual=0&thresh=auto"
    res = client.post(url, data=buf.tobytes(), content_type='image/jpeg')
    assert res.status_code == 200
    data = res.json()
    assert data["manual"] is False
    assert "thresh" in data


@pytest.mark.django_db
@pytest.mark.parametrize("eye_width, counted", [(25, 1), (12, 0)])
def test_distant_face_is_not_counted(client, gaze_service, monkeypatch, eye_width, counted):
    import cv2
    import dlib
    import numpy as np
    from main import gaze

    class Landmarks:
        def part(self, i):
            # points 36-41 and 42-47 outline the eyes, the others are irrelevant here
            x0 = 260 if i < 42 else 340
            dx, dy = [(0, 5), (.3, 0), (.7, 0), (1, 5), (.7, 10), (.3, 10)][i % 6]
            return dlib.point(int(x0 + dx * (eye_width - 1)), 150 + dy)

    monkeypatch.setattr(gaze, "face_detector", lambda gray: [dlib.rectangle(200, 80, 440, 320)])
    monkeypatch.setattr(gaze, "landmark_predictor", lambda gray, face: Landmarks())
    sid = f"distance_{eye_width}"
    frame = cv2.imencode('.jpg', np.full((360, 640, 3), 120, np.uint8))[1].tobytes()
    data = client.post(reverse('gaze_frame') + f"?sid={sid}&thresh=auto", data=frame, content_type='image/jpeg').json()
    assert bool(data.get("tooFar")) is (counted == 0)
    assert gaze_service.get_stats(sid)["frames"] == counted


def test_detector_pool_never_shares_a_detector():
    import threading
    import time
    from concurrent.futures import ThreadPoolExecutor
    from main.gaze import DetectorPool

    created = []

    class Detector:
        def __init__(self):
            self.lock = threading.Lock()
            created.append(self)

        def __call__(self, gray):
            assert self.lock.acquire(blocking=False), "detector used by two threads at once"
            time.sleep(0.002)
            self.lock.release()
            return gray

    pool = DetectorPool(4, factory=Detector)
    with ThreadPoolExecutor(12) as executor:
        assert list(executor.map(pool, range(200))) == list(range(200))
    assert 1 < len(created) <= 4
