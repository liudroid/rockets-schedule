#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""休斯顿火箭 2026-27 常规赛赛程自动更新（GitHub Actions 用，零依赖）

数据源：ESPN 开放 API
https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams/hou/schedule
全量重新生成 hou-rockets-2026-27.ics（UID 规则 hou-202627-g{gameId}@teleagent 稳定，
订阅端自动覆盖）；与基线做逐事件语义对比，有变化时写 .changed 与 changes.txt。
"""
import datetime
import json
import os
import re
import sys
import urllib.request

ESPN_URL = ('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/'
            'teams/hou/schedule')
ICS_NAME = 'hou-rockets-2026-27.ics'
UA = {'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124'}
GAME_LEN = datetime.timedelta(minutes=150)
WEEK_CN = ['周一', '周二', '周三', '周四', '周五', '周六', '周日']

CN_FULL = {
    'ATL': '亚特兰大老鹰', 'BOS': '波士顿凯尔特人', 'BKN': '布鲁克林篮网',
    'CHA': '夏洛特黄蜂', 'CHI': '芝加哥公牛', 'CLE': '克利夫兰骑士',
    'DAL': '达拉斯独行侠', 'DEN': '丹佛掘金', 'DET': '底特律活塞',
    'GS': '金州勇士', 'GSW': '金州勇士', 'HOU': '休斯顿火箭',
    'IND': '印第安纳步行者', 'LAC': '洛杉矶快船', 'LAL': '洛杉矶湖人',
    'MEM': '孟菲斯灰熊', 'MIL': '密尔沃基雄鹿', 'MIN': '明尼苏达森林狼',
    'NO': '新奥尔良鹈鹕', 'NOP': '新奥尔良鹈鹕', 'NY': '纽约尼克斯',
    'NYK': '纽约尼克斯', 'OKC': '俄克拉荷马城雷霆', 'ORL': '奥兰多魔术',
    'PHI': '费城76人', 'PHX': '菲尼克斯太阳', 'POR': '波特兰开拓者',
    'SAC': '萨克拉门托国王', 'SA': '圣安东尼奥马刺', 'SAS': '圣安东尼奥马刺',
    'TOR': '多伦多猛龙', 'UTAH': '犹他爵士', 'UTA': '犹他爵士',
    'WSH': '华盛顿奇才', 'WAS': '华盛顿奇才',
}
CN_SHORT = {
    'ATL': '老鹰', 'BOS': '凯尔特人', 'BKN': '篮网', 'CHA': '黄蜂',
    'CHI': '公牛', 'CLE': '骑士', 'DAL': '独行侠', 'DEN': '掘金',
    'DET': '活塞', 'GS': '勇士', 'GSW': '勇士', 'HOU': '火箭',
    'IND': '步行者', 'LAC': '快船', 'LAL': '湖人', 'MEM': '灰熊',
    'MIL': '雄鹿', 'MIN': '森林狼', 'NO': '鹈鹕', 'NOP': '鹈鹕',
    'NY': '尼克斯', 'NYK': '尼克斯', 'OKC': '雷霆', 'ORL': '魔术',
    'PHI': '76人', 'PHX': '太阳', 'POR': '开拓者', 'SAC': '国王',
    'SA': '马刺', 'SAS': '马刺', 'TOR': '猛龙', 'UTAH': '爵士',
    'UTA': '爵士', 'WSH': '奇才', 'WAS': '奇才',
}
TZ_ET, TZ_CT, TZ_MT, TZ_PT, TZ_AZ = 'ET', 'CT', 'MT', 'PT', 'AZ'
TEAM_TZ = {
    'ATL': TZ_ET, 'BOS': TZ_ET, 'BKN': TZ_ET, 'CHA': TZ_ET, 'CHI': TZ_ET,
    'CLE': TZ_ET, 'DET': TZ_ET, 'IND': TZ_ET, 'MIA': TZ_ET, 'MIL': TZ_ET,
    'NY': TZ_ET, 'ORL': TZ_ET, 'PHI': TZ_ET, 'TOR': TZ_ET, 'WSH': TZ_ET,
    'DAL': TZ_CT, 'HOU': TZ_CT, 'MEM': TZ_CT, 'MIN': TZ_CT, 'NO': TZ_CT,
    'OKC': TZ_CT, 'SA': TZ_CT,
    'DEN': TZ_MT, 'UTAH': TZ_MT,
    'GS': TZ_PT, 'LAC': TZ_PT, 'LAL': TZ_PT, 'POR': TZ_PT, 'SAC': TZ_PT,
    'PHX': TZ_AZ,
}
TZ_STD = {TZ_ET: -5, TZ_CT: -6, TZ_MT: -7, TZ_PT: -8, TZ_AZ: -7}
TZ_LABEL = {TZ_ET: '美东', TZ_CT: '美中', TZ_MT: '美山', TZ_PT: '美西', TZ_AZ: '亚利桑那'}
TZ_PREFIX = {TZ_ET: 'E', TZ_CT: 'C', TZ_MT: 'M', TZ_PT: 'P', TZ_AZ: 'M'}
CITY_CN = {
    'Houston': '休斯顿', 'Austin': '奥斯汀', 'Atlanta': '亚特兰大',
    'Milwaukee': '密尔沃基', 'Oklahoma City': '俄克拉荷马城', 'Boston': '波士顿',
    'Minneapolis': '明尼阿波利斯', 'Phoenix': '菲尼克斯', 'Denver': '丹佛',
    'San Francisco': '旧金山', 'Salt Lake City': '盐湖城', 'Washington': '华盛顿',
    'Miami': '迈阿密', 'Indianapolis': '印第安纳波利斯', 'Los Angeles': '洛杉矶',
    'Philadelphia': '费城', 'Chicago': '芝加哥', 'New York': '纽约',
    'Memphis': '孟菲斯', 'Cleveland': '克利夫兰', 'Brooklyn': '布鲁克林',
    'Detroit': '底特律', 'New Orleans': '新奥尔良', 'Charlotte': '夏洛特',
    'Orlando': '奥兰多', 'Sacramento': '萨克拉门托', 'Portland': '波特兰',
    'Toronto': '多伦多',
}


def esc(s):
    return (s.replace('\\', '\\\\').replace(';', '\\;')
             .replace(',', '\\,').replace('\n', '\\n'))


def fold(line):
    if len(line.encode('utf-8')) <= 75:
        return [line]
    parts, cur, cur_len, limit = [], '', 0, 75
    for ch in line:
        n = len(ch.encode('utf-8'))
        if cur_len + n > limit:
            parts.append(cur)
            cur, cur_len, limit = '', 0, 74
        cur += ch
        cur_len += n
    if cur:
        parts.append(cur)
    return [parts[0]] + [' ' + p for p in parts[1:]]


def nth_sunday(year, month, n):
    d = datetime.date(year, month, 1)
    return 1 + (6 - d.weekday()) % 7 + (n - 1) * 7


def is_dst(local_std_dt):
    y = local_std_dt.year
    start = datetime.datetime(y, 3, nth_sunday(y, 3, 2), 2, 0)
    end = datetime.datetime(y, 11, nth_sunday(y, 11, 1), 1, 0)
    return start <= local_std_dt < end


def venue_local(utc_dt, tz_key):
    off = datetime.timedelta(hours=TZ_STD[tz_key])
    local_std = (utc_dt + off).replace(tzinfo=None)
    dst = (tz_key != TZ_AZ) and is_dst(local_std)
    local = local_std + datetime.timedelta(hours=1) if dst else local_std
    abbr = TZ_PREFIX[tz_key] + ('DT' if dst else 'ST')
    return local, abbr


def fmt_cn(dt):
    return f'{dt.year}年{dt.month}月{dt.day}日（{WEEK_CN[dt.weekday()]}）{dt:%H:%M}'


def parse_utc(s):
    return datetime.datetime.fromisoformat(s.replace('Z', '+00:00'))


def unfold(text):
    lines, cur = [], ''
    for line in text.split('\r\n'):
        if line.startswith(' ') and cur:
            cur += line[1:]
        else:
            if cur:
                lines.append(cur)
            cur = line
    if cur:
        lines.append(cur)
    return lines


def split_events(ics_text):
    out, cur = [], None
    for line in ics_text.split('\r\n'):
        if line == 'BEGIN:VEVENT':
            cur = []
        if cur is not None:
            cur.append(line)
        if line == 'END:VEVENT':
            uid = next((l[4:] for l in cur if l.startswith('UID:')), '')
            dt = next((l[8:] for l in cur if l.startswith('DTSTART:')), '')
            out.append((uid, dt, cur))
            cur = None
    return out


def block_key(block):
    return [l for l in block if not l.startswith('DTSTAMP:')]


def field(block, prefix):
    for l in unfold('\r\n'.join(block)):
        if l.startswith(prefix):
            return l[len(prefix):]
    return ''


def fetch_json(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode('utf-8'))


def main():
    print('fetching ESPN hou schedule ...')
    d = fetch_json(ESPN_URL)
    events = sorted(d['events'], key=lambda e: e['date'])
    ts = d.get('timestamp', '')
    print('ESPN timestamp:', ts, ' events:', len(events))
    if len(events) < 60:
        raise RuntimeError('unexpected event count: %d' % len(events))
    now_utc = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')

    if len(events) >= 82:
        cover = '常规赛82场全部排定，季后赛另计'
    else:
        cover = '当前%d场，剩余场次待联盟补排，季后赛另计' % len(events)

    lines = [
        'BEGIN:VCALENDAR', 'VERSION:2.0',
        'PRODID:-//TeleAgent//Rockets 2026-27 Schedule//CN',
        'CALSCALE:GREGORIAN', 'METHOD:PUBLISH',
    ]
    lines.extend(fold('X-WR-CALNAME:' + esc('休斯顿火箭 2026-27赛季赛程')))
    lines.extend(fold('X-WR-CALDESC:' + esc(
        'NBA 2026-27赛季休斯顿火箭常规赛赛程（%s）。'
        '时间按UTC写入，导入后自动显示为本地时间（含北京时间）。'
        '数据源：ESPN，由 GitHub Actions 每日自动更新。' % cover)))
    lines.append('X-WR-TIMEZONE:Asia/Shanghai')

    new_blocks = []  # (uid, dtstart, block)
    for e in events:
        c = e['competitions'][0]
        utc_dt = parse_utc(e['date'])
        end_dt = utc_dt + GAME_LEN
        hou = opp = None
        for comp in c['competitors']:
            if comp['team']['abbreviation'] == 'HOU':
                hou = comp
            else:
                opp = comp
        is_home = hou['homeAway'] == 'home'
        opp_abbr = opp['team']['abbreviation']
        opp_full = CN_FULL.get(opp_abbr, opp['team']['displayName'])
        opp_short = CN_SHORT.get(opp_abbr, opp_abbr)
        venue = c['venue']['fullName'].replace(' (Houston)', '')
        city = c['venue']['address'].get('city', '')
        state = c['venue']['address'].get('state', '')
        city_cn = CITY_CN.get(city, city)
        venue_disp = venue + ('（丰田中心）' if venue == 'Toyota Center' else '')
        location = f'{venue_disp}，{city_cn}' + (f'（{state}）' if state else '')
        home_abbr = 'HOU' if is_home else opp_abbr
        tz_key = TEAM_TZ.get(home_abbr, TZ_CT)
        local_dt, tz_abbr = venue_local(utc_dt, tz_key)
        bj_dt = utc_dt + datetime.timedelta(hours=8)
        cup = any('NBA Cup' in (n.get('headline') or '') for n in (c.get('notes') or []))
        nat = []
        for b in c.get('broadcasts', []) or []:
            if b.get('market', {}).get('type') == 'National':
                nm = b.get('media', {}).get('shortName', '')
                if nm and nm not in nat:
                    nat.append(nm)
        done = c['status']['type']['state'] == 'post'
        result = ''
        if done:
            hs, os_ = int(hou['score']['value']), int(opp['score']['value'])
            result = f'结果：火箭 {hs} - {os_} {opp_short}（{"火箭胜" if hs > os_ else "火箭负"}）'
        summary = ('【NBA杯】' if cup else '') + (f'火箭 vs {opp_short}' if is_home else f'火箭 @ {opp_short}')
        desc = [
            f'NBA 2026-27 常规赛 · {"主场" if is_home else "客场"}' + (' · NBA杯小组赛' if cup else ''),
            f'休斯顿火箭 {"vs" if is_home else "@"} {opp_full}',
            f'北京时间：{fmt_cn(bj_dt)}',
            f'{TZ_LABEL[tz_key]}时间：{fmt_cn(local_dt)} {tz_abbr}',
            f'场馆：{venue_disp} · {city_cn}',
        ]
        if nat:
            desc.append('全美转播：' + '、'.join(nat))
        if result:
            desc.append(result)
        block = [
            'BEGIN:VEVENT',
            f'UID:hou-202627-g{e["id"]}@teleagent',
            f'DTSTAMP:{now_utc}',
            f'DTSTART:{utc_dt:%Y%m%dT%H%M%SZ}',
            f'DTEND:{end_dt:%Y%m%dT%H%M%SZ}',
            'SUMMARY:' + esc(summary),
            'LOCATION:' + esc(location),
            'DESCRIPTION:' + esc('\n'.join(desc)),
            'URL:https://www.espn.com/nba/game/_/id/' + str(e['id']),
            'STATUS:CONFIRMED',
            'TRANSP:TRANSPARENT',
            'END:VEVENT',
        ]
        blk = []
        for l in block:
            blk.extend(fold(l))
        new_blocks.append((f'hou-202627-g{e["id"]}@teleagent',
                           utc_dt.strftime('%Y%m%dT%H%M%SZ'), blk))

    for _, _, blk in sorted(new_blocks, key=lambda x: x[1]):
        lines.extend(blk)
    lines.append('END:VCALENDAR')
    new_ics = '\r\n'.join(lines) + '\r\n'

    # 与基线对比
    changes = []
    baseline = {}
    if os.path.exists(ICS_NAME):
        with open(ICS_NAME, encoding='utf-8', newline='') as f:
            for uid, dt, block in split_events(f.read()):
                baseline[uid] = (dt, block)
        print('baseline events loaded:', len(baseline))
    for uid, dt, blk in new_blocks:
        base = baseline.get(uid)
        if not base:
            bj = datetime.datetime.strptime(dt, '%Y%m%dT%H%M%SZ') + datetime.timedelta(hours=8)
            changes.append('新增场次：火箭（北京时间 %d-%02d-%02d %02d:%02d）' % (
                bj.year, bj.month, bj.day, bj.hour, bj.minute))
            continue
        if block_key(blk) == block_key(base[1]):
            continue
        old_desc = field(base[1], 'DESCRIPTION:')
        new_desc = field(blk, 'DESCRIPTION:')
        if '结果：' in new_desc and '结果：' not in old_desc:
            m = re.search(r'结果：火箭 (\d+) - (\d+) (\S+)（火箭(胜|负)）', new_desc)
            if m:
                changes.append('比分：火箭 %s - %s %s（火箭%s）' % (m.group(1), m.group(2), m.group(3), m.group(4)))
                continue
        if base[0] != dt:
            changes.append('时间变更：一场火箭比赛的开球时间已调整（UID %s，%s → %s）' % (
                uid.split('-g')[1][:8], base[0], dt))
            continue
        changes.append('信息更新：一场火箭比赛详情有变化（UID %s）' % uid.split('-g')[1][:8])
    for uid in baseline:
        if uid not in {b[0] for b in new_blocks}:
            changes.append('注意：基线中的场次 %s 在 ESPN 数据中消失' % uid.split('-g')[1][:8])

    with open(ICS_NAME, 'w', encoding='utf-8', newline='') as f:
        f.write(new_ics)
    print('events rendered:', len(new_blocks))

    if changes:
        title = 'rockets update: %d 处变化' % len(changes)
        with open('changes.txt', 'w', encoding='utf-8') as f:
            f.write(title + '\n')
            for c in changes:
                f.write('- ' + c + '\n')
        with open('.changed', 'w') as f:
            f.write('1')
        print(title)
        for c in changes:
            print(' -', c)
    else:
        print('no changes')


if __name__ == '__main__':
    main()
