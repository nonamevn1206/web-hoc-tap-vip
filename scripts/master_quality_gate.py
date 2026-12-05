"""Read-only, bounded review report. Flags evidence gaps, never rewrites or publishes content."""
import argparse,json,sqlite3,re
from collections import Counter
from pathlib import Path
from contextlib import closing

def review(conn,root):
    conn.row_factory=sqlite3.Row; totals=Counter(); examples={}
    tables={r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    def flag(rule,key):
        totals[rule]+=1
        if len(examples.setdefault(rule,[]))<30:examples[rule].append(key)
    if 'exam_sets' in tables:
        global_signatures=set()
        for row in conn.execute('SELECT id,slug,title,exam_type,skill,content_json,questions_json FROM exam_sets'):
            totals['exam_rows']+=1; key=row['slug']
            try: c=json.loads(row['content_json']); qs=json.loads(row['questions_json']); assert isinstance(c,dict) and isinstance(qs,list)
            except (ValueError,TypeError,AssertionError):flag('invalid_exam_json',key);continue
            if re.search(r'\bofficial\b|đề thi thật',row['title'],re.I) and not c.get('rights_verified'):flag('official_label_requires_review',key)
            if not qs:flag('empty_questions',key)
            ids=set()
            for q in qs:
                if not isinstance(q,dict):flag('invalid_question',key);continue
                qid=str(q.get('id','')); ref=key+':'+qid
                if not qid or qid in ids:flag('missing_or_repeated_question_id',ref)
                ids.add(qid)
                stem=' '.join(str(q.get('question') or q.get('prompt') or '').casefold().split())
                opts=q.get('options') or q.get('choices') or []
                if stem and opts:
                    sig=(stem,json.dumps(opts,ensure_ascii=False,sort_keys=True))
                    if sig in global_signatures:flag('duplicate_prompt_and_choices_review',ref)
                    global_signatures.add(sig)
                if isinstance(opts,list) and opts and 'answer_index' in q and (type(q['answer_index']) is not int or not 0<=q['answer_index']<len(opts)):flag('bad_answer_index',ref)
                for field in ('audio_url','image_url','figure_url','audio'):
                    v=q.get(field)
                    if isinstance(v,str) and v.startswith('/assets/'):
                        path=(root/'web_portal'/v.lstrip('/')).resolve()
                        if not path.is_relative_to((root/'web_portal/assets').resolve()) or not path.is_file():flag('missing_or_invalid_local_media',ref+':'+field)
    if 'vocab' in tables:
        for label,where in [('missing_vietnamese_meaning',"trim(coalesce(meaning_vi,''))=''"),('identical_meaning_review',"lower(trim(word))=lower(trim(meaning_vi))"),('long_meaning_review',"length(trim(meaning_vi))>100")]:
            totals[label]=conn.execute('SELECT count(*) FROM vocab WHERE '+where).fetchone()[0]
            examples[label]=[str(r[0]) for r in conn.execute('SELECT id FROM vocab WHERE '+where+' LIMIT 30')]
    return dict(counts=dict(totals),examples=examples,notice='Structural heuristics only; not a content, license, CEFR or psychometric certification.')

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--db',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    if not a.db.is_file():raise FileNotFoundError(a.db)
    if a.out.exists():raise FileExistsError('Choose a new report path')
    with closing(sqlite3.connect(a.db.resolve().as_uri()+'?mode=ro',uri=True)) as c: report=review(c,Path(__file__).resolve().parents[1])
    a.out.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps(report['counts'],ensure_ascii=False))
if __name__=='__main__':main()
