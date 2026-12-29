"""新しく出たCDのジャケ写を、ゲームに足す。GitHub Actions が毎朝動かす(手でも動く: python tools/update_jackets.py)

1. 超ときめき♡宣伝部の公式サイト(toki-sen.com)の作品一覧から、発売日を過ぎた新しい作品を探す
2. ジャケ写を img フォルダに入れる(sin=シングル、al=アルバム、mal=ミニアルバム、ep=EP、dig=配信だけの曲)
3. ゲームが使う1枚の絵 jk/グループ名.js を作り直す
"""
import base64, datetime, html, io, json, re, sys, time, unicodedata, urllib.parse, urllib.request
from pathlib import Path
from PIL import Image, ImageCms, ImageOps

ROOT = Path(__file__).resolve().parent.parent
# ライブ音源や別バージョンは、新しい作品ではないので入れない
SKIP = re.compile(r'concert|コンサート|ライブ|\blive\b|first take|special edition|remix|\bver\.', re.I)
KIND = {'single': 'sin', 'album': 'al', 'mini album': 'mal', 'mini-album': 'mal', 'ep': 'ep', 'digital': 'dig'}


def get(url):
    url = urllib.parse.quote(url, safe=":/?&=%#+~,;@!$'()*")
    for wait in (3, 10, 0):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (compatible; jacket-updater/1.0)'}), timeout=30) as r:
                return r.read()
        except OSError:
            if not wait:
                raise
            time.sleep(wait)


def text(s):
    return html.unescape(re.sub(r'<[^>]+>', '', s)).strip()


def tokisen():
    page = get('https://toki-sen.com/discography').decode('utf-8')
    for item in page.split('class="music-list-item"')[1:]:
        link, date, cat, image = re.search(r'<h3><a href="(/musics/\d+)">(.*?)</a>', item, re.S), re.search(r'datetime="([\d-]+)"', item), re.search(r'music-category">(.*?)</div>', item, re.S), re.search(r'<img[^>]* src="([^"]+)"', item)
        if link and date and cat and image:
            yield {'id': link[1], 'title': text(link[2]), 'date': date[1], 'kind': text(cat[1]), 'image': urllib.parse.urljoin('https://toki-sen.com', html.unescape(image[1]))}


# since: この日までの作品は、もう手で入れてある
GROUPS = {
    'tokisen': {'read': tokisen, 'since': '2026-05-20'},
}


def plain(name):
    return re.sub(r'[\W_]', '', unicodedata.normalize('NFKC', name)).lower()


def releases(g, has_dig):
    today = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).date().isoformat()
    items = list(g['read']())
    if not items:
        raise ValueError('1つも読めない。公式サイトの作りが変わったかもしれない')
    out = []
    for r in sorted(items, key=lambda r: r['date']):
        kind = KIND.get(r['kind'].lower())
        if kind and (kind != 'dig' or has_dig) and g['since'] < r['date'] <= today and not SKIP.search(r['title']):
            out.append((kind, r))
    return out


def picture(path):
    im = Image.open(path)
    icc = im.info.get('icc_profile')
    alpha = im.mode in ('RGBA', 'LA', 'P')
    im = im.convert('RGBA') if alpha else im
    if icc and im.mode in ('RGB', 'RGBA', 'CMYK'):
        try:
            im = ImageCms.profileToProfile(im, ImageCms.ImageCmsProfile(io.BytesIO(icc)), ImageCms.createProfile('sRGB'), outputMode='RGBA' if im.mode == 'RGBA' else 'RGB')
        except ImageCms.PyCMSError:
            pass
    return im.convert('RGBA')


def build(js, data, folder):
    cols, cell, files = data['cols'], data['cell'], data['files']
    data['rows'] = -(-len(files) // cols)
    sheet = Image.new('RGBA', (cols * cell, data['rows'] * cell))
    for i, f in enumerate(files):
        im = ImageOps.fit(picture(folder / f), (cell, cell), Image.LANCZOS)
        sheet.paste(im, (i % cols * cell, i // cols * cell), im)
    buf = io.BytesIO()
    sheet.save(buf, 'WEBP', quality=84, method=6)
    data['src'] = 'data:image/webp;base64,' + base64.b64encode(buf.getvalue()).decode()
    js.write_text(f"(window.JK ||= {{}}).{js.stem} = {json.dumps(data, ensure_ascii=False, separators=(',', ':'))};\n", encoding='utf-8', newline='\n')


def main():
    failed = 0
    for name, g in GROUPS.items():
        js = ROOT / 'jk' / f'{name}.js'
        if not js.exists():
            continue
        data = json.loads(js.read_text(encoding='utf-8').split('=', 2)[2].strip().rstrip(';'))
        folder = next(d for d in (ROOT / f'img-{name}', ROOT / 'img') if d.is_dir())
        files, names, ids = data['files'], data.setdefault('names', {}), data.setdefault('ids', [])
        mark = re.search(r'[-_]', files[0])[0]
        pad = 2 if re.search(r'[-_]0', files[0]) else 1
        try:
            found = releases(g, any(f.startswith('dig') for f in files))
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
            print(f'{name}: 公式サイトの一覧を取れなかった({e})')
            failed += 1
            continue
        have, added = {(re.match('[a-z]+', f)[0], plain(t)) for f, t in names.items()}, 0
        for kind, r in found:
            title = r['title']
            if r['id'] in ids or (kind, plain(title)) in have:
                continue
            try:
                im = picture(io.BytesIO(get(r['image'])))
                size = min(1000, *im.size)
                im = ImageOps.fit(Image.alpha_composite(Image.new('RGBA', im.size, 'white'), im).convert('RGB'), (size, size), Image.LANCZOS)
            except (OSError, KeyError) as e:
                print(f'{name}: {title} のジャケ写を取れなかった({e})')
                failed += 1
                continue
            no = max([int(m[1]) for f in files if (m := re.match(rf'{kind}{mark}(\d+)\.', f))] or [0]) + 1
            f = f'{kind}{mark}{no:0{pad}d}.jpg'
            im.save(folder / f, quality=90)
            files.append(f)  # いつも最後に足す。途中に入れると、保存してある「えらんだCD」がずれる
            names[f] = title
            ids.append(r['id'])
            have.add((kind, plain(title)))
            added += 1
            print(f"{name}: 追加 {f} {r['date']} {title}")
        if added:
            build(js, data, folder)
        else:
            print(f'{name}: 新しいCDなし({len(files)}枚)')
    return 1 if failed else 0


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    sys.exit(main())
