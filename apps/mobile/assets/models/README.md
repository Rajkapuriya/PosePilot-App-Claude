# On-device models

| File | Source | Licence | SHA-256 |
|---|---|---|---|
| `movenet_singlepose_lightning_int8.tflite` | [google/movenet](https://www.kaggle.com/models/google/movenet/TfLite/singlepose-lightning-tflite-int8) (TfLite, singlepose-lightning-tflite-int8, v1) | Apache 2.0 | `cd7cc22fa946e5d146a7b98d496853e1923e22828d3972d579973f27f91bb105` |

Input `uint8 [1,192,192,3]`, output `float32 [1,1,17,3]` (y, x, score). It finds body joints only;
it cannot identify a person, and no keypoints leave the device.
