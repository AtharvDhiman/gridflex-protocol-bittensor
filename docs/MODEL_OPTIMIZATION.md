# Model optimization

Train using `python -m scripts.train_models` inside the training environment. Ridge models use seeded synthetic 24-hour series and splits of 120 training, 30 calibration and 30 held-out days. Feature order is sine of hour, cosine of hour, most recent load, most recent PV and current tariff. Target quantities and metrics are in the registry.

FP32 artifacts were checked with ONNX Checker, ONNX Runtime CPU and original-model parity. Browser inference uses a Web Worker with ONNX Runtime Web's WASM provider. The tested Ridge export uses an ONNX-ML operator. Dynamic quantization did not find an eligible standard domain graph and the 285-byte FP32 artifacts remain the selected version.

The separate 6,144-step CPU PPO run exports a 12-input, three-output inference graph. In 30 held-out cases the constrained controller passed feasibility. Average modeled cost was $290.23 against $265.44 for business-as-usual and $215.38 for the centralized optimizer. PPO remains experimental. Its projection and benchmark report are available under `gridflex/rl.py` and `models/ppo-experimental.json`.
