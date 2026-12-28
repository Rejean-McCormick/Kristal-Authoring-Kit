"""Explicit private build adapter for the Framework documentary companion."""
import importlib.util, json
from pathlib import Path

def load_framework(framework):
    p=(Path(framework)/'tools/v11/documentary_companion.py').resolve(strict=True)
    spec=importlib.util.spec_from_file_location('framework_documentary_companion',p)
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    return mod

def build(out,framework,documents,facts,allowed,proofs,deferred):
    """Never register or promote these derived records as canonical artifacts."""
    f=load_framework(framework)
    out=Path(out);packet=f.packet(documents,facts,allowed,proofs,deferred)
    result=f.validate(packet,documents,facts,allowed,proofs,deferred)
    for name,data in [('documentary-companion.json',packet),('documentary-companion-report.json',result)]:
        with (out/name).open('xb') as stream:stream.write(f.encode(data)+b'\n')
    return result
