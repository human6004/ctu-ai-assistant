"""Run in a private namespace of the attached notebook, with one compiler per model."""

import importlib.util
import json
import subprocess
import sys
from functools import lru_cache


def tool_key(req):
    tools = req.get("tools") or []
    if (
        req.get("tool_choice") != "required"
        or not tools
        or any(t["type"] != "function" for t in tools)
    ):
        raise ValueError("Only CTU required single-function mode is supported")
    names = [t["function"]["name"] for t in tools]
    if len(set(names)) != len(names):
        raise ValueError("Duplicate tool names")
    return json.dumps([t["function"] for t in tools], ensure_ascii=False)


def setup(tok, llm):
    if importlib.util.find_spec("xgrammar") is None:
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pip",
                "install",
                "--disable-pip-version-check",
                "-q",
                "--only-binary=:all:",
                "--no-deps",
                "apache-tvm-ffi>=0.1.11",
                "xgrammar==0.2.9",
            ],
            check=True,
            capture_output=True,
            timeout=120,
        )
    import torch
    import xgrammar as xgr
    from xgrammar.contrib.hf import LogitsProcessor

    compiler = xgr.GrammarCompiler(
        xgr.TokenizerInfo.from_huggingface(tok, vocab_size=llm.config.vocab_size)
    )

    @lru_cache(maxsize=2)
    def compile_schema(encoded):
        return compiler.compile_json_schema(encoded, strict_mode=True)

    @lru_cache(maxsize=16)
    def compile_tools(encoded):
        G = xgr.Grammar

        def literal(s):
            return G.from_ebnf("root ::= " + json.dumps(s))

        branches = []
        # Keep each schema at its own root so local $defs and $refs remain correct.
        for fn in json.loads(encoded):
            start = '<tool_call>\n{"name": ' + json.dumps(fn["name"]) + ', "arguments": '
            args = G.from_json_schema(
                json.dumps(fn["parameters"], ensure_ascii=False), strict_mode=True
            )
            branches.append(G.concat(literal(start), args, literal("}\n</tool_call>")))
        return compiler.compile_grammar(G.union(*branches) if len(branches) > 1 else branches[0])

    @torch.inference_mode()
    def infer(req):
        if req["task"] == "agent":
            grammar = compile_tools(tool_key(req))
        elif req["task"] in ("verifier","document"):
            grammar = compile_schema(json.dumps(req["schema"], ensure_ascii=False))
        else:
            raise ValueError("Unsupported task")
        text = tok.apply_chat_template(
            req["messages"], tools=req.get("tools"), tokenize=False, add_generation_prompt=True
        )
        data = tok(text, add_special_tokens=False, return_tensors="pt").to(llm.device)
        n = data.input_ids.shape[1]
        if n >= 16384 or not 0 < req["limit"] <= 512:
            raise ValueError("Token limit")
        y = llm.generate(
            **data,
            do_sample=False,
            max_new_tokens=req["limit"],
            logits_processor=[LogitsProcessor(grammar)],
        )
        raw = tok.decode(y[0, n:], skip_special_tokens=True)
        matcher = xgr.GrammarMatcher(grammar, terminate_without_stop_token=True)
        if not matcher.accept_string(raw) or not matcher.is_terminated():
            raise ValueError("Incomplete constrained output")
        return raw

    return infer
