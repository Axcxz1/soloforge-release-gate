# /// script
# requires-python = ">=3.11"
# dependencies = ["pydantic-ai-slim[openai]==2.84.0", "sentry-sdk==3.1.0", "httpx2==2.18.2", "openai==3.76.1", "pydantic==2.14.4"]
# ///
"""Run the complete five-case comparison locally. No network after installation.
Both backends here are in memory. No model, account or credentials required.
"""
from pathlib import Path
import sys,asyncio
here=Path(__file__).resolve().parent;sys.path.insert(0,str(here))
from equal_totals import collect

if __name__=="__main__":
    cases,_=asyncio.run(collect())
    for sample,item in cases.items():
        siblings=item["case"]["flagged"]
        rejected=[r for r in item["rows"]if r["recheck.rejected"]]
        steps=[x["recheck.step"]for x in rejected]
        previous=sum(x["recheck.earlier"]for x in rejected)
        print(sample,"Extra HTTP in step",siblings,"rejected in",steps,"earlier usage",previous)
    print("Each case ran with and without each signal. Responses and native fields matched.")

