# Face models (OpenCV Zoo)

Downloaded from [opencv/opencv_zoo](https://github.com/opencv/opencv_zoo) and used by
`scripts/facekit.py` (OpenCV DNN, CPU):

| file | model | upstream license |
|---|---|---|
| `face_detection_yunet_2023mar.onnx` | YuNet face detector | MIT (models/face_detection_yunet in opencv_zoo) |
| `face_recognition_sface_2021dec.onnx` | SFace face recognizer | Apache-2.0 (models/face_recognition_sface in opencv_zoo) |

Re-download if missing:

```bash
curl -LO https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx
curl -LO https://github.com/opencv/opencv_zoo/raw/main/models/face_recognition_sface/face_recognition_sface_2021dec.onnx
```