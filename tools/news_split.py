"""이슈 목록(data/news.json)을 아티팩트 DB 용 보름 단위 문서로 나눈다(12/17).

ArtifactData 는 문서 하나가 262KB 를 넘으면 쓰지 못한다. 90일치는 이 한도를 넘으므로
news 컬렉션에 2026-12a(1~15일), 2026-12b(16일~말일) 처럼 나눠 저장한다.
아티팩트 화면은 news 컬렉션의 모든 문서를 합쳐 읽는다.

사용: python3 tools/news_split.py <DB 를 내려받은 폴더> <출력 폴더>
 - DB 폴더: ArtifactData list(collection "news", out_dir) 로 받은 <out_dir>/news
 - 내용이 바뀐 문서만 출력 폴더에 쓰고, 할 일(set, delete)을 한 줄씩 출력한다.
"""
import json, os, sys

LIMIT = 250000


def key(d):
    return d[:7] + ('a' if d[8:10] <= '15' else 'b')


def split(news):
    out = {}
    for x in news['items']:
        out.setdefault(key(x['date']), []).append(x)
    return out


def main(db, out):
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    news = json.load(open(os.path.join(root, 'data', 'news.json')))
    docs = split(news)
    assert sum(map(len, docs.values())) == len(news['items'])
    old = {}
    for f in os.listdir(db) if os.path.isdir(db) else []:
        if f.endswith('.json'):
            j = json.load(open(os.path.join(db, f)))
            old[f[:-5]] = j if 'items' in j else j.get('data', {})
    os.makedirs(out, exist_ok=True)
    newest = max(docs)
    for k in sorted(docs):
        # 가장 최근 문서는 화면의 갱신 날짜(updated)를 위해 항상 쓴다
        if k != newest and old.get(k, {}).get('items') == docs[k]:
            print('keep  ', k, len(docs[k]), '건')
            continue
        s = json.dumps({'updated': news['updated'], 'items': docs[k]}, ensure_ascii=False, separators=(',', ':'))
        n = len(s.encode())
        if n > LIMIT:
            sys.exit(f'{k} 문서가 {n} bytes 로 한도를 넘음')
        p = os.path.join(out, k + '.json')
        open(p, 'w').write(s)
        print('set   ', k, len(docs[k]), '건', n, 'bytes', p)
    for k in sorted(set(old) - set(docs)):
        print('delete', k)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
