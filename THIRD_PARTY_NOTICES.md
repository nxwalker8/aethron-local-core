# Third-party notices

AETHRON's application layer, product identity and interface are maintained as AETHRON. The model weights and inference runtime are third-party components. Required provenance and licence information is recorded here.

## Model weights

The model weights are distributed by Loyal AI at https://huggingface.co/LoyalAI/loyal-6gb. The model card identifies the checkpoint as a 26.90B-parameter ternary model based on Qwen3.8-27B and licensed under Apache License 2.0. The model file is downloaded separately during installation, verified by SHA-256, and renamed locally to `aethron.gguf` for the AETHRON runtime.

The base architecture is associated with Qwen3.8-27B by the Qwen team. Retain all applicable Apache 2.0 notices when redistributing model files or derivative distributions.

## Inference runtime

The inference server is built from llama.cpp: https://github.com/ggml-org/llama.cpp. The installation script checks out the exact upstream commit specified by the model publisher and applies the matching runtime patch. Retain the llama.cpp licence and notices when redistributing runtime binaries.

## Scope

AETHRON does not claim to have independently trained the third-party foundation weights. AETHRON-specific application code, local storage, web interface and integration layer are separate from the upstream model artefacts.
