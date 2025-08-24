import cv2
import mediapipe as mp

def is_face_larger_than_half(image_path):
    mp_face_detection = mp.solutions.face_detection
    image = cv2.imread(image_path)
    with mp_face_detection.FaceDetection(min_detection_confidence=0.2) as face_detection:
        results = face_detection.process(image)
    
        if not results.detections:
            return False
    
        for detection in results.detections:
            bboxC = detection.location_data.relative_bounding_box
            ih, iw, _ = image.shape
            x, y, w, h = int(bboxC.xmin * iw), int(bboxC.ymin * ih), int(bboxC.width * iw), int(bboxC.height * ih)
            face_area = w * h
            image_area = iw * ih
            if face_area > 0.5 * image_area:
                return True
            else:
                return False
    return False
