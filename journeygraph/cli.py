import argparse,json
from pathlib import Path
from .adobe import normalize_export
from .models import Dataset
from .retrieval import Retriever
from .agents import make_workflow

def main():
    p=argparse.ArgumentParser(); sub=p.add_subparsers(dest='cmd',required=True)
    norm=sub.add_parser('normalize'); norm.add_argument('input'); norm.add_argument('output')
    ask=sub.add_parser('ask'); ask.add_argument('input'); ask.add_argument('question'); ask.add_argument('--entity'); ask.add_argument('--local',action='store_true')
    args=p.parse_args()
    if args.cmd=='normalize': Path(args.output).write_text(normalize_export(json.loads(Path(args.input).read_text())).model_dump_json(indent=2))
    else:
        r=Retriever(Dataset.model_validate_json(Path(args.input).read_text())); s=make_workflow(r,use_langgraph=not args.local)({'question':args.question,'entity_id':args.entity,'depth':3}); print(s['answer'])
if __name__=='__main__': main()
