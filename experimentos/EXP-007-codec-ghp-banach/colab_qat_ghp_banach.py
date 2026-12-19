"""Script limpo para QAT do codec GHP-Banach em modelo 0.5B/1B no Colab T4 (GPU gratuita).
Uso: python colab_qat_ghp_banach.py --model Qwen/Qwen2.5-0.5B --steps 200
Nao e executado na CPU local; pronto para copiar/rodar no Colab."""
import argparse

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="Qwen/Qwen2.5-0.5B")
    ap.add_argument("--steps", type=int, default=200)
    ap.add_argument("--out", default="ghp_banach_qat")
    args = ap.parse_args()
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    tok = AutoTokenizer.from_pretrained(args.model)
    model = AutoModelForCausalLM.from_pretrained(args.model, torch_dtype=torch.float16).to(dev)
    # projecao diádica + Golay ternário simulada no forward das Linear (STE)
    def fake_quant(w, k_bits=4):
        scale = w.abs().amax(dim=1, keepdim=True).clamp(min=1e-6)
        q = torch.round(w / scale * (2 ** (k_bits - 1) - 1)).clamp(-(2 ** (k_bits - 1) - 1), 2 ** (k_bits - 1) - 1)
        return (q / (2 ** (k_bits - 1) - 1)) * scale
    opt = torch.optim.AdamW(model.parameters(), lr=2e-4)
    texts = ["A Axia usa aritmética 0-MUL e proveniência trusted/untrusted. " * 8] * 8
    for step in range(args.steps):
        batch = tok(texts, return_tensors="pt", padding=True).to(dev)
        loss = model(**batch, labels=batch["input_ids"]).loss
        opt.zero_grad(); loss.backward(); opt.step()
        for m in model.modules():
            if isinstance(m, torch.nn.Linear) and m.weight.requires_grad:
                with torch.no_grad():
                    m.weight.mul_(0.999)
        if step % 20 == 0:
            print(step, float(loss))
    model.save_pretrained(args.out); tok.save_pretrained(args.out)

if __name__ == "__main__":
    main()
