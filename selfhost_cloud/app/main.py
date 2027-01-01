#!/usr/bin/env python3
"""Self-hosted Link app: ingress page plus a background watch loop."""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
import os
from pathlib import Path
import re
import secrets
import threading
import time

from admin import AdminCheck, core_command
import changes
from connection import probe_voice
from manager import Manager, Refused
from supervisor import Supervisor

try:
    # Optional: a fault in the update check must never stop the watch that
    # keeps Cloud working (a crashed app stays stopped even after an update).
    from update_gate import Gate
except Exception:  # noqa: BLE001
    logging.getLogger("selfhost_cloud").exception("Update check unavailable")
    Gate = None

INGRESS_PEER = "172.30.32.2"
MAX_BODY = 65536
INTERVAL = int(os.environ.get("SELFHOST_WATCH_SECONDS", "300"))
LOG = logging.getLogger("selfhost_cloud")

# Texts mark the words that depend on the running Core with %HA%, %LINK% and %PRODUCT%
# (see naming.py); the script fills them from ERA_JSON, which the server replaces.
PAGE = """<!doctype html><html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Self-hosted Link</title><style>
:root{color-scheme:light dark;--bg:light-dark(#fafafa,#111);--card:light-dark(#fff,#1c1c1c);--field:light-dark(#f1f3f4,#282828);--fg:light-dark(#212121,#e1e1e1);--muted:light-dark(#5f6368,#a5a5a5);--accent:light-dark(#006594,#7fd3ff);--on-accent:light-dark(#fff,#12212a);--line:light-dark(#e0e0e0,#383838);--error:light-dark(#b3261e,#ff8a80);--ok:light-dark(#2e7d32,#81c784);--warn:light-dark(#a85b00,#ffb74d)}
:root[data-theme=dark]{color-scheme:dark}:root[data-theme=light]{color-scheme:light}
*{box-sizing:border-box}
body{font:15px/1.55 Roboto,system-ui,-apple-system,'Segoe UI',sans-serif;margin:0;padding:20px 16px 32px;overflow-wrap:anywhere;background:var(--bg);color:var(--fg);-webkit-text-size-adjust:100%}
main{max-width:40rem;margin:0 auto;display:flex;flex-direction:column;gap:16px}
h1{font-size:1.375rem;font-weight:500;line-height:1.3;margin:0}h2{font-size:1.0625rem;font-weight:500;line-height:1.35;margin:0 0 8px}
p{margin:0 0 12px}p:empty{margin:0}
header{display:flex;align-items:center;gap:12px;padding-inline:4px}header svg{width:40px;height:40px;flex:none;color:var(--accent)}
section,#hero,#news{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:20px}
section>:last-child,section>details>:last-child{margin-bottom:0}
#hero{display:flex;gap:16px;align-items:flex-start;--tone:var(--muted)}
#hero[data-tone=ok]{--tone:var(--ok)}#hero[data-tone=info]{--tone:var(--accent)}#hero[data-tone=warn]{--tone:var(--warn)}#hero[data-tone=error]{--tone:var(--error)}
.badge{flex:none;width:44px;height:44px;border-radius:50%;display:grid;place-items:center;color:var(--tone);background:color-mix(in srgb,var(--tone) 14%,transparent)}
.badge svg{width:24px;height:24px;display:none}.badge .i-idle{display:block}
#hero[data-tone] .badge .i-idle{display:none}#hero[data-tone=idle] .badge .i-idle,#hero[data-tone=ok] .badge .i-ok,#hero[data-tone=info] .badge .i-info,#hero[data-tone=warn] .badge .i-warn,#hero[data-tone=error] .badge .i-warn{display:block}
.grow{flex:1;min-width:0}#summary{margin:0;min-height:44px;display:flex;align-items:center;font-size:1.0625rem}
#kit{margin:8px 0 0;font-size:.875rem;color:var(--muted)}
#rollback{border-color:var(--warn)}
.actions{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-block-start:16px}.actions:empty{display:none}
button{min-height:44px;padding:8px 20px;font:inherit;font-weight:500;color:var(--accent);background:color-mix(in srgb,var(--accent) 12%,transparent);border:1px solid transparent;border-radius:999px;cursor:pointer}
button:hover:enabled{background:color-mix(in srgb,var(--accent) 20%,transparent)}
button.main{background:var(--accent);color:var(--on-accent);border-color:var(--accent)}
button.main:hover:enabled{background:color-mix(in srgb,var(--accent) 88%,var(--fg))}
button.danger{color:var(--error);background:none;margin-inline-start:auto}button.danger:hover:enabled{background:color-mix(in srgb,var(--error) 12%,transparent)}
button:disabled{opacity:.5;cursor:default}
button:focus-visible,input:focus-visible,summary:focus-visible,a:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
input{display:block;margin-block:4px 0;min-height:44px;font:inherit;width:100%;padding:8px 12px;color:var(--fg);background:var(--field);border:1px solid var(--line);border-radius:10px}
input::placeholder{color:var(--muted)}input[type=file]{padding:14px;background:none;border:2px dashed var(--line);cursor:pointer}
input::file-selector-button{min-height:44px;margin-inline-end:12px;padding:8px 20px;font:inherit;font-weight:500;color:var(--accent);background:color-mix(in srgb,var(--accent) 12%,transparent);border:0;border-radius:999px;cursor:pointer}
label{display:block;margin-block-start:16px;font-weight:500}.vrow{display:flex;gap:8px;align-items:flex-end}.vrow label{flex:1;min-width:0}.vrow input{font-weight:400}
summary{cursor:pointer;font-weight:500;min-height:44px;display:flex;align-items:center;gap:8px;list-style:none}summary::-webkit-details-marker{display:none}
summary::after{content:'';width:8px;height:8px;margin-inline-start:auto;margin-inline-end:4px;border:solid var(--muted);border-width:0 2px 2px 0;transform:rotate(45deg)}details[open]>summary::after{transform:rotate(225deg)}
#v-probe{margin-block-start:16px}#v-probe:empty{display:none}
#v-own{border-block-start:1px solid var(--line);margin-block-start:12px;padding-block-start:8px}
#news{padding-block:8px}#news ul{margin:4px 0 12px;padding-inline-start:20px;color:var(--muted)}#news li{margin-block:4px}
#facts{display:grid;grid-template-columns:fit-content(45%) 1fr;margin:0}
dt,dd{padding-block:10px;border-block-end:1px solid var(--line)}dt{padding-inline-end:20px;color:var(--muted)}dd{margin:0;text-align:end}
dt:last-of-type,dd:last-of-type{border-block-end:0;font-size:.8125rem}dd:last-of-type{color:var(--muted)}
@media (max-width:26rem){#facts{display:block}dt{border:0;padding-block:10px 0;font-size:.875rem}dd{text-align:start;padding-block-start:2px}button.danger{margin-inline-start:0}.vrow{flex-direction:column;align-items:stretch}.vrow button{align-self:flex-start}}
#result{position:sticky;bottom:12px;margin:0;padding:14px 18px;border-radius:12px;background:var(--field);border:1px solid var(--line);box-shadow:0 4px 16px rgba(0,0,0,.18)}#result:empty{display:none}
a{color:var(--accent)}.err{color:var(--error)}
[hidden]{display:none}</style>
<script>
// Inside Home Assistant (a same-origin ingress frame, no sandbox) follow its theme: the dark flag and
// its colours. Opened elsewhere, or when Home Assistant does not allow the look, the OS setting.
// Runs here in the head, before the body is parsed, so the first paint already has the right look.
const HA_COLORS={'--primary-background-color':'--bg','--secondary-background-color':'--field','--card-background-color':'--card','--primary-text-color':'--fg','--secondary-text-color':'--muted','--primary-color':'--accent','--text-primary-color':'--on-accent','--divider-color':'--line','--error-color':'--error','--success-color':'--ok','--warning-color':'--warn'};
let themeSeen;
function haTheme(){try{const p=window.parent;if(!p||p===window)return null;const h=p.document.querySelector('home-assistant'),hass=h&&h.hass;
 if(!hass||!hass.themes||typeof hass.themes.darkMode!=='boolean')return null;const cs=p.getComputedStyle(p.document.documentElement),colors={};
 for(const k in HA_COLORS){const v=cs.getPropertyValue(k).trim();if(/^[#\\w\\s(),.%-]{1,64}$/.test(v))colors[HA_COLORS[k]]=v}
 return {dark:hass.themes.darkMode,colors}}catch(_){return null}}
function applyTheme(){const t=haTheme(),seen=JSON.stringify(t);if(seen===themeSeen)return;themeSeen=seen;const r=document.documentElement;
 for(const k in HA_COLORS)r.style.removeProperty(HA_COLORS[k]);
 if(!t){delete r.dataset.theme;return}
 r.dataset.theme=t.dark?'dark':'light';for(const k in t.colors)r.style.setProperty(k,t.colors[k])}
applyTheme();
try{new MutationObserver(applyTheme).observe(window.parent.document.documentElement,{attributes:true,attributeFilter:['style','class']})}catch(_){}
setInterval(applyTheme,2000);
</script>
<main><header><svg viewBox="0 0 40 40" aria-hidden="true"><rect width="40" height="40" rx="12" fill="currentColor" opacity=".14"/><g fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round"><path d="M17 23l6-6"/><path d="M18.5 13.5l2.5-2.5a5.7 5.7 0 018 8l-2.5 2.5"/><path d="M21.500 26.5L19 29a5.700 5.700 0 01-8-8l2.500-2.500"/></g></svg><h1>Self-hosted Link</h1></header>
<div id="hero" data-tone="idle"><span class="badge"><svg class="i-idle" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 12h.01M12 12h.01M18 12h.01"/></svg><svg class="i-ok" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg><svg class="i-info" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 11v7M12 6.5h.01"/></svg><svg class="i-warn" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 6v8M12 18h.01"/></svg></span><div class="grow"><p id="summary" role="status"></p><p id="kit" hidden></p></div></div>
<section id="rollback" hidden><h2 id="rb-title"></h2><p id="rb-help"></p><div class="actions"><button class="main" id="do-rollback"></button></div></section>
<section id="install" hidden><h2 data-t="installTitle"></h2><p id="install-help" data-t="installHelp"></p>
<input id="file" type="file" aria-labelledby="install-help" accept=".json,application/json"><div class="actions"><button class="main" id="do-install" data-t="install"></button></div></section>
<section id="migrate" hidden><h2 data-t="migrateTitle"></h2><p data-t="migrateHelp"></p>
<div class="actions"><button class="main" id="do-migrate" data-t="migrate"></button></div></section>
<section id="account" hidden><h2 data-t="accountTitle"></h2><p id="portal-help"></p><div class="actions"><button class="main" id="do-portal"></button></div></section>
<section id="manage" hidden><h2 data-t="manageTitle"></h2><dl id="facts"></dl><div class="actions"><button id="do-repair" data-t="repair"></button>
<button id="do-undo" data-t="undo" hidden></button><button class="danger" id="do-remove" data-t="remove"></button></div></section>
<section id="voice" hidden><h2 data-t="voiceTitle"></h2><p id="v-state" role="status"></p><p id="bv-state" role="status"></p>
<details id="v-own"><summary data-t="ownVoiceTitle"></summary><p data-t="voiceHelp"></p>
<div class="vrow"><label><span data-t="sttLabel"></span> <input id="v-stt" inputmode="url" placeholder="tcp://192.168.1.10:10300"></label><button class="vcheck" data-k="stt" data-t="check"></button></div>
<div class="vrow"><label><span data-t="ttsLabel"></span> <input id="v-tts" inputmode="url" placeholder="tcp://192.168.1.10:10200"></label><button class="vcheck" data-k="tts" data-t="check"></button></div>
<div class="vrow"><label><span data-t="ttsJaLabel"></span> <input id="v-tts_ja" inputmode="url" placeholder="tcp://192.168.1.10:10201"></label><button class="vcheck" data-k="tts_ja" data-t="check"></button></div>
<p id="v-probe" role="status"></p><div class="actions"><button class="main" id="do-voice" data-t="saveVoice"></button></div></details></section>
<section id="official" hidden><h2 id="of-title"></h2><p id="of-help"></p><div class="actions"><button id="do-official"></button></div></section>
<details id="news" hidden><summary id="news-title"></summary><ul id="news-list"></ul></details>
<p id="result" role="status"></p></main>
<script>
const token=TOKEN;const haLang=()=>{try{return window.parent.document.querySelector('home-assistant').hass.language||''}catch(_){return ''}};const lang=(haLang()||navigator.language||'en').slice(0,2);const $=s=>document.querySelector(s);
// 'cloud' before Core 2026.12, 'link' from it on, null when unknown (Link, with the menu named both ways).
let era=ERA_JSON;const news=NEWS_JSON;
const ALL={en:{manageTitle:'Connection',accountTitle:'Account',installTitle:'Connect to your %LINK% server',installHelp:'Choose ha-connection.json from your server administrator. Home Assistant restarts once.',install:'Connect',repair:'Repair',remove:'Disconnect',working:'Working… Home Assistant may restart. Reopen this page in two minutes.',
notInstalled:'Not connected yet.',checking:'Checking…',confirmRemove:'Disconnect and restore the original configuration? Home Assistant restarts.',
core:'Home Assistant',shim:'%LINK% connection',server:'Server',lastCheck:'Last check',failed:'Stopped:',
migrateTitle:'Move the existing %LINK% connection',migrateHelp:'An older self-hosted %LINK% copy is installed. Move it to this app so it keeps working after updates. Your %LINK% login stays; Home Assistant restarts once.',migrate:'Move to this app',undo:'Undo move',confirmUndo:'Put the older copy back? Home Assistant restarts.',
voiceTitle:'Voice',ownVoiceTitle:'Your own voice services (advanced)',voiceHelp:'%LINK% speech can use your own Wyoming speech-to-text and text-to-speech services instead of Basic voice. Enter tcp://IP:port on your home network, or leave all empty to turn %LINK% voice off. Saving restarts Home Assistant once.',check:'Check',saveVoice:'Save voice services',
sttLabel:'Speech-to-text (STT)',ttsLabel:'Text-to-speech (TTS)',ttsJaLabel:'Text-to-speech for Japanese (optional)',voiceOn:'Voice: on',voiceOff:'Voice: off',voiceUnavailable:'Voice: stopped',voiceBadSettings:'the saved addresses are not valid; enter them again.',voiceNeedsUpdate:'Home Assistant changed; update this app.',noChange:'Nothing changed.',
probe:{ok:'Responds as expected.',wrong_service:'Something answers, but not the expected Wyoming service.',unreachable:'No answer from this address.',cannot_check_loopback:'127.0.0.1 means Home Assistant’s own host; this app cannot check it. Save and try a voice command.'},
reasons:{admin_required:'Only a Home Assistant administrator can do this.',bad_voice:'Use tcp:// followed by a private IP and port, and fill in both STT and TTS.',bad_voice_uri:'Use tcp:// followed by a private IP and port.',bad_request:'The request was not understood. Reload this page.',failed:'Something went wrong. Reload this page to see the current state, then try again.',ingress_only:'This page is out of date. Reload it.',restart_failed:'Home Assistant could not be restarted, so nothing was saved.',busy_backup:'Home Assistant is busy (for example with a backup). Try again in a few minutes.',not_installed:'Connect first.',voice_pending:'This Home Assistant uses local voice through %LINK%. Moving it will be possible in a later version.',unknown_layout:'The installed %LINK% copy is not one this app knows; nothing was changed.',use_undo:'Use Undo move instead.',nothing_to_undo:'There is nothing to undo.',no_previous_copy:'No older copy found.',already_installed:'Already connected.',previous_setup_app:'An older setup app installed %LINK% here. Moving it to this app is not available yet.',custom_cloud_exists:'Another custom %LINK% integration is installed.',cloud_login_exists:'A %LINK% login already exists; it is kept as is.',cloud_configured:'configuration.yaml already has a cloud: section.',configuration_unreadable:'configuration.yaml could not be read safely. Check it for a top-level key that appears twice, a << merge key or a second --- document, fix it and try again.',check_failed:'Home Assistant rejected the configuration; nothing was changed.',logged_in:'Sign out of %LINK% first.',configuration_changed:'configuration.yaml changed since setup; edit it by hand or keep the connection.',not_connection_file:'This is not a connection file.',bad_server_address:'The server address in the file is not valid.',fragment_mismatch:'The file was edited; ask for a new one.',bad_keys:'The keys in the file are not valid.',not_json:'This is not a connection file.',unsafe_file:'A file or folder this app needs is missing or is not a normal one (for example a link), so nothing was changed. Ask your server administrator.',busy:'Another action is running.',restart_needed:'The change was made, but Home Assistant’s configuration check failed or it could not be restarted. Check Settings → System → Repairs, then restart Home Assistant to finish.'}},
ko:{manageTitle:'연결',accountTitle:'계정',installTitle:'%LINK% 서버에 연결',installHelp:'서버 관리자에게 받은 ha-connection.json을 선택하세요. Home Assistant가 한 번 재시작됩니다.',install:'연결',repair:'복구',remove:'연결 해제',working:'작업 중… Home Assistant가 재시작될 수 있습니다. 2분 뒤 이 화면을 다시 여세요.',
notInstalled:'아직 연결되지 않았습니다.',checking:'확인 중…',confirmRemove:'연결을 해제하고 원래 설정으로 되돌릴까요? Home Assistant가 재시작됩니다.',
core:'Home Assistant',shim:'%LINK% 연결',server:'서버',lastCheck:'마지막 확인',failed:'중지됨:',
migrateTitle:'기존 %LINK% 연결 옮기기',migrateHelp:'예전 방식의 자체 %LINK% 사본이 설치돼 있습니다. 업데이트 뒤에도 계속 동작하도록 이 앱으로 옮기세요. %LINK% 로그인은 그대로이고 Home Assistant가 한 번 재시작됩니다.',migrate:'이 앱으로 옮기기',undo:'옮기기 되돌리기',confirmUndo:'예전 사본으로 되돌릴까요? Home Assistant가 재시작됩니다.',
voiceTitle:'음성',ownVoiceTitle:'직접 운영하는 음성 서비스(고급)',voiceHelp:'기본 음성 대신 집의 Wyoming 음성 인식·음성 합성 서비스를 %LINK% 음성에 쓸 수 있습니다. 집 네트워크의 tcp://IP:포트를 입력하세요. 모두 비워 두면 %LINK% 음성이 꺼집니다. 저장하면 Home Assistant가 한 번 재시작됩니다.',check:'확인',saveVoice:'음성 서비스 저장',
sttLabel:'음성 인식(STT)',ttsLabel:'음성 합성(TTS)',ttsJaLabel:'일본어 음성 합성(선택 사항)',voiceOn:'음성: 켜짐',voiceOff:'음성: 꺼짐',voiceUnavailable:'음성: 멈춤',voiceBadSettings:'저장된 주소가 올바르지 않습니다. 다시 입력하세요.',voiceNeedsUpdate:'Home Assistant가 바뀌었습니다. 이 앱을 업데이트하세요.',noChange:'바뀐 것이 없습니다.',
probe:{ok:'정상 응답합니다.',wrong_service:'응답은 있지만 기대한 Wyoming 서비스가 아닙니다.',unreachable:'이 주소에서 응답이 없습니다.',cannot_check_loopback:'127.0.0.1은 Home Assistant 자신의 주소라 이 앱에서는 확인할 수 없습니다. 저장한 뒤 음성 명령으로 확인하세요.'},
reasons:{admin_required:'Home Assistant 관리자만 이 작업을 할 수 있습니다.',bad_voice:'tcp:// 뒤에 사설 IP와 포트를 쓰고, STT와 TTS를 모두 입력하세요.',bad_voice_uri:'tcp:// 뒤에 사설 IP와 포트를 쓰세요.',bad_request:'요청을 이해하지 못했습니다. 이 화면을 새로고침하세요.',failed:'문제가 생겼습니다. 이 화면을 새로고침해 현재 상태를 확인한 뒤 다시 시도하세요.',ingress_only:'화면이 오래됐습니다. 새로고침하세요.',restart_failed:'Home Assistant를 재시작하지 못해 저장하지 않았습니다.',busy_backup:'Home Assistant가 다른 작업(백업 등)을 하고 있습니다. 몇 분 뒤 다시 시도하세요.',not_installed:'먼저 연결하세요.',voice_pending:'이 Home Assistant는 %LINK%를 통한 로컬 음성을 씁니다. 옮기기는 이후 버전에서 지원할 예정입니다.',unknown_layout:'설치된 %LINK% 사본을 알아볼 수 없어 아무것도 바꾸지 않았습니다.',use_undo:'대신 옮기기 되돌리기를 쓰세요.',nothing_to_undo:'되돌릴 것이 없습니다.',no_previous_copy:'예전 사본이 없습니다.',already_installed:'이미 연결돼 있습니다.',previous_setup_app:'이전 설치 앱으로 설치된 %LINK%가 있습니다. 이 앱으로 옮기는 기능은 아직 없습니다.',custom_cloud_exists:'다른 사용자 지정 %LINK% 통합 구성 요소가 설치돼 있습니다.',cloud_login_exists:'기존 %LINK% 로그인이 있어 그대로 둡니다.',cloud_configured:'configuration.yaml에 이미 cloud: 설정이 있습니다.',configuration_unreadable:'configuration.yaml을 안전하게 읽을 수 없습니다. 최상위 키가 두 번 나오거나 << 병합 키나 두 번째 --- 문서가 있는지 확인해 고친 뒤 다시 시도하세요.',check_failed:'Home Assistant가 설정을 거부해 아무것도 바꾸지 않았습니다.',logged_in:'먼저 %LINK%에서 로그아웃하세요.',configuration_changed:'설치 뒤 configuration.yaml이 바뀌었습니다.',not_connection_file:'연결 파일이 아닙니다.',bad_server_address:'파일의 서버 주소가 올바르지 않습니다.',fragment_mismatch:'파일이 수정됐습니다. 새 파일을 받으세요.',bad_keys:'파일의 키가 올바르지 않습니다.',not_json:'연결 파일이 아닙니다.',unsafe_file:'이 앱에 필요한 파일이나 폴더가 없거나 일반 파일·폴더가 아니어서(예: 링크) 아무것도 바꾸지 않았습니다. 서버 관리자에게 문의하세요.',busy:'다른 작업이 진행 중입니다.',restart_needed:'변경은 적용됐지만 Home Assistant 설정 검사가 실패했거나 재시작하지 못했습니다. 설정 → 시스템 → 문제 해결 항목을 확인한 뒤 Home Assistant를 재시작해 마무리하세요.'}},
ja:{manageTitle:'接続',accountTitle:'アカウント',installTitle:'%LINK%サーバーに接続',installHelp:'サーバー管理者から受け取ったha-connection.jsonを選択してください。Home Assistantが一度再起動します。',install:'接続',repair:'修復',remove:'接続解除',working:'処理中…Home Assistantが再起動する場合があります。2分後にこの画面を開き直してください。',
notInstalled:'まだ接続されていません。',checking:'確認中…',confirmRemove:'接続を解除して元の設定に戻しますか？Home Assistantが再起動します。',
core:'Home Assistant',shim:'%LINK%接続',server:'サーバー',lastCheck:'最終確認',failed:'停止中：',
migrateTitle:'既存の%LINK%接続を移行',migrateHelp:'以前の方式でセルフホストした%LINK%のコピーがインストールされています。更新後も動作するようこのアプリへ移行してください。%LINK%のログインはそのままで、Home Assistantが一度再起動します。',migrate:'このアプリへ移行',undo:'移行を元に戻す',confirmUndo:'以前のコピーに戻しますか？Home Assistantが再起動します。',
voiceTitle:'音声',ownVoiceTitle:'自分で運用する音声サービス（上級者向け）',voiceHelp:'基本音声の代わりに自宅のWyoming音声認識・テキスト読み上げサービスを%LINK%音声に使えます。自宅ネットワークのtcp://IP:ポートを入力してください。すべて空にすると%LINK%音声がオフになります。保存するとHome Assistantが一度再起動します。',check:'確認',saveVoice:'音声サービスを保存',
sttLabel:'音声認識（STT）',ttsLabel:'テキスト読み上げ（TTS）',ttsJaLabel:'日本語のテキスト読み上げ（任意）',voiceOn:'音声：オン',voiceOff:'音声：オフ',voiceUnavailable:'音声：停止中',voiceBadSettings:'保存されたアドレスが正しくありません。入力し直してください。',voiceNeedsUpdate:'Home Assistantが変わりました。このアプリを更新してください。',noChange:'変更はありません。',
probe:{ok:'正常に応答しています。',wrong_service:'応答はありますが、想定したWyomingサービスではありません。',unreachable:'このアドレスから応答がありません。',cannot_check_loopback:'127.0.0.1はHome Assistant自身のアドレスのため、このアプリからは確認できません。保存してから音声コマンドで確認してください。'},
reasons:{admin_required:'この操作はHome Assistantの管理者のみ実行できます。',bad_voice:'tcp://の後にプライベートIPとポートを書き、STTとTTSの両方を入力してください。',bad_voice_uri:'tcp://の後にプライベートIPとポートを書いてください。',bad_request:'リクエストを理解できませんでした。この画面を再読み込みしてください。',failed:'問題が発生しました。この画面を再読み込みして現在の状態を確認してから、もう一度お試しください。',ingress_only:'画面が古くなっています。再読み込みしてください。',restart_failed:'Home Assistantを再起動できなかったため保存していません。',busy_backup:'Home Assistantが別の処理（バックアップなど）を実行中です。数分後にもう一度お試しください。',not_installed:'先に接続してください。',voice_pending:'このHome Assistantは%LINK%経由のローカル音声を使っています。移行は今後のバージョンで対応します。',unknown_layout:'インストールされている%LINK%のコピーを認識できないため、何も変更していません。',use_undo:'「移行を元に戻す」を使ってください。',nothing_to_undo:'元に戻すものがありません。',no_previous_copy:'以前のコピーはありません。',already_installed:'すでに接続されています。',previous_setup_app:'以前のセットアップアプリで入れた%LINK%があります。このアプリへの移行はまだできません。',custom_cloud_exists:'別のカスタム%LINK%統合がインストールされています。',cloud_login_exists:'既存の%LINK%ログインがあるため、そのままにします。',cloud_configured:'configuration.yamlにcloud:設定があります。',configuration_unreadable:'configuration.yamlを安全に読めません。最上位のキーの重複、<<マージキー、2つ目の---ドキュメントがないか確認して直してから、もう一度お試しください。',check_failed:'Home Assistantが設定を拒否したため、何も変更していません。',logged_in:'先に%LINK%からログアウトしてください。',configuration_changed:'セットアップ後にconfiguration.yamlが変更されています。',not_connection_file:'接続ファイルではありません。',bad_server_address:'ファイルのサーバーアドレスが正しくありません。',fragment_mismatch:'ファイルが編集されています。新しいファイルを受け取ってください。',bad_keys:'ファイルの鍵が正しくありません。',not_json:'接続ファイルではありません。',unsafe_file:'このアプリに必要なファイルまたはフォルダーがないか、通常のものではない（リンクなど）ため、何も変更していません。サーバー管理者に相談してください。',busy:'別の処理が実行中です。',restart_needed:'変更は適用されましたが、Home Assistantの設定チェックが失敗したか再起動できませんでした。「設定→システム→修復」を確認してからHome Assistantを再起動して完了してください。'}}};
const MORE={en:{portal:'Open %LINK% account page',portalHelp:'Backups, password and sign-out for your %LINK% account, on your own server.',portalLink:'Open the %LINK% account page (this link works once, for 60 seconds)',signedIn:'%LINK% is connected and signed in.',signIn:'%LINK% is ready. Sign in under Settings → %HA%.',offline:'Signed in, but Home Assistant cannot reach your %LINK% server right now. It retries by itself.',
 starting:'Waiting for Home Assistant to start %LINK%…',remote:'Remote access',on:'On',off:'Off',app:'App',details:'Details',coreUpdate:'Home Assistant update',upd:{blocked:'The installed version must not be used with %LINK%; install a newer one under Settings → System → Updates',no_update:'None offered',compatible:'{v}: checked, safe for %LINK%',held:'{v}: would stop %LINK%, do not install',unchecked:'{v}: not checked yet, do not install for now',other:'{v}: do not install for now',stopped:'The update check is not running; do not install Home Assistant updates for now'},
 states:{running:'Running',failed_closed:'Stopped to keep your login safe',builtin_setup_failed:'Home Assistant’s own %LINK% did not start'},
 events:{installed_restarting:'Connected; Home Assistant is restarting',installed_login_next:'Connected; Home Assistant is restarting',migrated_restarting:'Moved to this app; Home Assistant is restarting',migrated:'Moved to this app; Home Assistant is restarting',voice_saved_restarting:'Voice services saved; Home Assistant is restarting',voice_unchanged:'Voice services unchanged',switch_recovered:'An interrupted switch was finished or undone',needs_repair:'Needs attention; press Repair',ok:'All good',waiting_for_shim:'Waiting for Home Assistant to restart',shim_not_loaded:'Home Assistant did not load %LINK%; %LINK% is off until a newer app supports this version',rollback_started:'Going back to the earlier Home Assistant version…',rollback_running:'Going back to the earlier Home Assistant version…',rollback_failed:'Going back did not work; nothing changed. You can try again.',restarted:'Restarted Home Assistant to apply a fix',restart_deferred_busy:'Waiting for a backup or update to finish before restarting',repair_limit:'A restart did not fix it; press Repair to try once more',check_failed:'Home Assistant rejected its configuration; nothing was changed',needs_update:'%LINK% paused: this Home Assistant version is not supported yet',needs_config:'configuration.yaml does not match the server',cloud_disconnected:'Cannot reach the %LINK% server',server_update_needed:'The server needs an update; ask your server administrator',core_not_running:'Home Assistant is not running',unknown_shim_state:'Unknown state',restart_needed:'The change was made, but Home Assistant still needs a restart'},
 reasons:{portal_unavailable:'The %LINK% account page cannot be opened right now. Check that %LINK% is signed in, then try again.',cloud_login_exists:'This Home Assistant already has a %LINK% login (for example from a Nabu Casa trial). It is kept as is; sign out under Settings → %HA%, then connect again.',cloud_configured:'configuration.yaml already has a cloud: section. Remove that section yourself only if you know it is unused, or ask your server administrator.',unknown_layout:'An older %LINK% copy is installed that this app does not recognize. Nothing was changed; ask your server administrator.',custom_cloud_exists:'Another custom %LINK% integration is installed. Nothing was changed; ask your server administrator.',configuration_changed:'configuration.yaml changed after setup, so the app will not undo it automatically. Keep the connection, or ask your server administrator.',no_rollback:'There is no earlier version to go back to.'},
 kit:{errors:{unauthorized:'the server refused the sign-in',token_unavailable:'the sign-in could not be checked',not_supported:'the server does not offer it',rate_limited:'too many requests',server_unavailable:'the server is not available',unreachable:'the server did not answer',too_large:'the server sent an unusable kit',invalid_kit:'the server sent an unusable kit',foreign_kit:'the kit is from another server',storage_unsafe:'it could not be saved',storage_failed:'it could not be saved',key_invalid:'its key file is not usable',settings_unavailable:'the connection settings could not be read'},label:'Server recovery kit',ok:'up to date ({d})',saved:'last saved {d}; the last try failed ({e})',none:'not yet; Home Assistant fetches it after %LINK% sign-in, then once a day',noneErr:'not yet; last error: {e}',paused:'not fetched while the official %LINK% is in use',last:'last saved {d}'},
 rollbackTitle:'Get %LINK% back now',rollbackHelp:'%LINK% stopped after a Home Assistant update and worked on an earlier version. You can go back to that version now, or wait for a newer app that supports this one. Home Assistant makes a backup first; changes made since the update may be undone.',rollback:'Go back to {v}',confirmRollback:'Go back to Home Assistant {v}? A backup is made first, then Home Assistant restarts. Changes since the update may be undone.'},
ko:{portal:'%LINK% 계정 페이지 열기',portalHelp:'백업, 비밀번호, 로그아웃 등 %LINK% 계정 관리를 직접 운영하는 서버에서 합니다.',portalLink:'%LINK% 계정 페이지 열기(이 링크는 60초 동안 한 번만 쓸 수 있음)',signedIn:'%LINK%가 연결돼 있고 로그인돼 있습니다.',signIn:'%LINK% 준비 완료. 설정 → %HA%에서 로그인하세요.',offline:'로그인은 돼 있지만 지금 %LINK% 서버에 연결되지 않습니다. 스스로 다시 연결을 시도합니다.',
 starting:'Home Assistant가 %LINK%를 시작하기를 기다리는 중…',remote:'원격 접속',on:'켜짐',off:'꺼짐',app:'앱',details:'자세히',coreUpdate:'Home Assistant 업데이트',upd:{blocked:'지금 설치된 버전은 %LINK%와 함께 쓰면 안 됩니다. 설정 → 시스템 → 업데이트에서 더 새로운 버전을 설치하세요',no_update:'없음',compatible:'{v}: 검사 완료, 설치해도 %LINK%에 문제없음',held:'{v}: %LINK%가 멈추는 버전, 설치하지 마세요',unchecked:'{v}: 아직 검사하지 못함, 지금은 설치하지 마세요',other:'{v}: 지금은 설치하지 마세요',stopped:'업데이트 검사가 멈춰 있습니다. 지금은 Home Assistant 업데이트를 설치하지 마세요'},
 states:{running:'동작 중',failed_closed:'로그인을 보호하려고 멈춤',builtin_setup_failed:'Home Assistant 기본 %LINK%가 시작되지 않음'},
 events:{installed_restarting:'연결함. Home Assistant 재시작 중',installed_login_next:'연결함. Home Assistant 재시작 중',migrated_restarting:'이 앱으로 옮김. Home Assistant 재시작 중',migrated:'이 앱으로 옮김. Home Assistant 재시작 중',voice_saved_restarting:'음성 서비스를 저장함. Home Assistant 재시작 중',voice_unchanged:'음성 서비스 변경 없음',switch_recovered:'중단된 전환을 마무리하거나 되돌림',needs_repair:'확인이 필요합니다. 복구를 누르세요',ok:'정상',waiting_for_shim:'Home Assistant 재시작을 기다리는 중',shim_not_loaded:'Home Assistant가 %LINK%를 불러오지 않았습니다. 이 버전을 지원하는 새 앱이 나올 때까지 %LINK%가 꺼져 있습니다',rollback_started:'이전 Home Assistant 버전으로 되돌리는 중…',rollback_running:'이전 Home Assistant 버전으로 되돌리는 중…',rollback_failed:'되돌리지 못해 아무것도 바뀌지 않았습니다. 다시 시도할 수 있습니다.',restarted:'문제를 고치려고 Home Assistant를 재시작함',restart_deferred_busy:'백업·업데이트가 끝나면 재시작합니다',repair_limit:'재시작으로 고쳐지지 않았습니다. 복구를 눌러 한 번 더 시도할 수 있습니다',check_failed:'Home Assistant가 설정을 거부해 아무것도 바꾸지 않음',needs_update:'%LINK% 멈춤: 이 Home Assistant 버전은 아직 지원하지 않습니다',needs_config:'configuration.yaml이 서버와 맞지 않음',cloud_disconnected:'%LINK% 서버에 연결되지 않음',server_update_needed:'서버 업데이트가 필요합니다. 서버 관리자에게 문의하세요',core_not_running:'Home Assistant가 실행 중이 아님',unknown_shim_state:'알 수 없는 상태',restart_needed:'변경은 적용됐지만 Home Assistant 재시작이 필요합니다'},
 reasons:{portal_unavailable:'지금은 %LINK% 계정 페이지를 열 수 없습니다. %LINK%에 로그인돼 있는지 확인한 뒤 다시 시도하세요.',cloud_login_exists:'이 Home Assistant에 이미 %LINK% 로그인이 있습니다(예: Nabu Casa 체험). 그대로 두었습니다. 설정 → %HA%에서 로그아웃한 뒤 다시 연결하세요.',cloud_configured:'configuration.yaml에 이미 cloud: 설정이 있습니다. 쓰지 않는 것이 확실할 때만 직접 지우거나, 서버 관리자에게 문의하세요.',unknown_layout:'이 앱이 알아보지 못하는 예전 %LINK% 사본이 있습니다. 아무것도 바꾸지 않았습니다. 서버 관리자에게 문의하세요.',custom_cloud_exists:'다른 사용자 지정 %LINK% 통합 구성 요소가 설치돼 있습니다. 아무것도 바꾸지 않았습니다. 서버 관리자에게 문의하세요.',configuration_changed:'설치 뒤 configuration.yaml이 바뀌어 앱이 자동으로 되돌리지 않습니다. 연결을 유지하거나 서버 관리자에게 문의하세요.',no_rollback:'되돌릴 이전 버전이 없습니다.'},
 kit:{errors:{unauthorized:'서버가 로그인을 거부함',token_unavailable:'로그인을 확인하지 못함',not_supported:'서버가 제공하지 않음',rate_limited:'요청이 너무 많음',server_unavailable:'서버를 쓸 수 없음',unreachable:'서버가 응답하지 않음',too_large:'서버가 보낸 키트를 쓸 수 없음',invalid_kit:'서버가 보낸 키트를 쓸 수 없음',foreign_kit:'다른 서버의 키트임',storage_unsafe:'저장하지 못함',storage_failed:'저장하지 못함',key_invalid:'키 파일을 쓸 수 없음',settings_unavailable:'연결 설정을 읽지 못함'},label:'서버 복구 키트',ok:'최신({d})',saved:'마지막 저장 {d}, 마지막 시도는 실패({e})',none:'아직 없음. %LINK% 로그인 뒤 Home Assistant가 받아 오고, 그 뒤 하루에 한 번 받습니다',noneErr:'아직 없음. 마지막 오류: {e}',paused:'공식 %LINK%를 쓰는 동안에는 받지 않습니다',last:'마지막 저장 {d}'},
 rollbackTitle:'지금 %LINK% 되살리기',rollbackHelp:'Home Assistant 업데이트 뒤 %LINK%가 멈췄고, 이전 버전에서는 동작했습니다. 지금 그 버전으로 되돌리거나, 이 버전을 지원하는 새 앱을 기다릴 수 있습니다. Home Assistant가 먼저 백업합니다. 업데이트 뒤 바꾼 내용은 되돌려질 수 있습니다.',rollback:'{v}(으)로 되돌리기',confirmRollback:'Home Assistant {v}(으)로 되돌릴까요? 먼저 백업한 뒤 Home Assistant가 재시작됩니다. 업데이트 뒤 바꾼 내용은 되돌려질 수 있습니다.'},
ja:{portal:'%LINK%アカウントページを開く',portalHelp:'バックアップ、パスワード、ログアウトなど%LINK%アカウントの管理を自分のサーバーで行います。',portalLink:'%LINK%アカウントページを開く（このリンクは60秒間、一度だけ使えます）',signedIn:'%LINK%に接続され、ログインしています。',signIn:'%LINK%の準備ができました。「設定→%HA%」でログインしてください。',offline:'ログイン済みですが、今は%LINK%サーバーに接続できません。自動で再接続を試みます。',
 starting:'Home Assistantが%LINK%を起動するのを待っています…',remote:'リモートアクセス',on:'オン',off:'オフ',app:'アプリ',details:'詳細',coreUpdate:'Home Assistantの更新',upd:{blocked:'インストール済みのバージョンは%LINK%と一緒に使えません。「設定→システム→アップデート」から新しいバージョンをインストールしてください',no_update:'なし',compatible:'{v}：確認済み、%LINK%に問題なし',held:'{v}：%LINK%が止まるため、インストールしないでください',unchecked:'{v}：まだ確認できていないため、今はインストールしないでください',other:'{v}：今はインストールしないでください',stopped:'更新の確認が止まっています。今はHome Assistantの更新をインストールしないでください'},
 states:{running:'動作中',failed_closed:'ログインを守るため停止中',builtin_setup_failed:'Home Assistant標準の%LINK%が起動しませんでした'},
 events:{installed_restarting:'接続しました。Home Assistantを再起動しています',installed_login_next:'接続しました。Home Assistantを再起動しています',migrated_restarting:'このアプリへ移行しました。Home Assistantを再起動しています',migrated:'このアプリへ移行しました。Home Assistantを再起動しています',voice_saved_restarting:'音声サービスを保存しました。Home Assistantを再起動しています',voice_unchanged:'音声サービスの変更なし',switch_recovered:'中断した切り替えを完了したか、元に戻しました',needs_repair:'確認が必要です。「修復」を押してください',ok:'正常',waiting_for_shim:'Home Assistantの再起動を待っています',shim_not_loaded:'Home Assistantが%LINK%を読み込みませんでした。このバージョンに対応する新しいアプリが出るまで%LINK%はオフです',rollback_started:'以前のHome Assistantバージョンに戻しています…',rollback_running:'以前のHome Assistantバージョンに戻しています…',rollback_failed:'戻せませんでした。何も変わっていません。もう一度試せます。',restarted:'修正のためHome Assistantを再起動しました',restart_deferred_busy:'バックアップ・更新の完了後に再起動します',repair_limit:'再起動では直りませんでした。「修復」でもう一度試せます',check_failed:'Home Assistantが設定を拒否したため、何も変更していません',needs_update:'%LINK%停止中：このHome Assistantバージョンはまだ未対応です',needs_config:'configuration.yamlがサーバーと一致しません',cloud_disconnected:'%LINK%サーバーに接続できません',server_update_needed:'サーバーの更新が必要です。サーバー管理者に連絡してください',core_not_running:'Home Assistantが動作していません',unknown_shim_state:'不明な状態',restart_needed:'変更は適用されましたが、Home Assistantの再起動が必要です'},
 reasons:{portal_unavailable:'今は%LINK%アカウントページを開けません。%LINK%にログインしているか確認してから、もう一度お試しください。',cloud_login_exists:'このHome Assistantにはすでに%LINK%ログインがあります（Nabu Casaの試用など）。そのままにしています。「設定→%HA%」でログアウトしてから接続し直してください。',cloud_configured:'configuration.yamlにすでにcloud:設定があります。使っていないと確実な場合だけご自身で削除するか、サーバー管理者に相談してください。',unknown_layout:'このアプリが認識できない以前の%LINK%コピーがあります。何も変更していません。サーバー管理者に相談してください。',custom_cloud_exists:'別のカスタム%LINK%統合がインストールされています。何も変更していません。サーバー管理者に相談してください。',configuration_changed:'セットアップ後にconfiguration.yamlが変更されたため、アプリは自動では元に戻しません。接続を維持するか、サーバー管理者に相談してください。',no_rollback:'戻せる以前のバージョンがありません。'},
 kit:{errors:{unauthorized:'サーバーがログインを拒否しました',token_unavailable:'ログインを確認できませんでした',not_supported:'サーバーが提供していません',rate_limited:'リクエストが多すぎます',server_unavailable:'サーバーを利用できません',unreachable:'サーバーが応答しませんでした',too_large:'サーバーから届いたキットを使えません',invalid_kit:'サーバーから届いたキットを使えません',foreign_kit:'別のサーバーのキットです',storage_unsafe:'保存できませんでした',storage_failed:'保存できませんでした',key_invalid:'鍵ファイルを使えません',settings_unavailable:'接続設定を読み込めませんでした'},label:'サーバー復旧キット',ok:'最新（{d}）',saved:'最終保存：{d}、最後の試行は失敗（{e}）',none:'まだありません。%LINK%にログインするとHome Assistantが取得し、以後1日1回取得します',noneErr:'まだありません。最後のエラー：{e}',paused:'公式の%LINK%を使っている間は取得しません',last:'最終保存：{d}'},
 rollbackTitle:'今すぐ%LINK%を復旧する',rollbackHelp:'Home Assistantの更新後に%LINK%が止まり、以前のバージョンでは動作していました。今すぐそのバージョンに戻すか、現在のバージョンに対応する新しいアプリを待つことができます。Home Assistantが先にバックアップを作成します。更新後に加えた変更は失われる場合があります。',rollback:'{v}に戻す',confirmRollback:'Home Assistant {v}に戻しますか？先にバックアップを作成してからHome Assistantが再起動します。更新後に加えた変更は失われる場合があります。'}};
const OFF={en:{title:'Official %HA%',help:'Switch this Home Assistant to the official %HA% by Nabu Casa, for example to look at it or to use a Nabu Casa subscription. %PRODUCT% stops until you come back: remote access, Google and voice through your server are off. Your %PRODUCT% login and settings are kept and come back unchanged. Home Assistant stops and starts once.',use:'Use the official %HA%',confirmUse:'Switch to the official %HA% now? Home Assistant stops and starts once.',
 paused:'Home Assistant is using the official %HA%. %PRODUCT% is paused; its login and settings are kept.',back:'Back to %PRODUCT%',backHelp:'Puts %PRODUCT% back exactly as it was. Anything signed in on the official %LINK% is kept aside. Home Assistant stops and starts once.',confirmBack:'Go back to %PRODUCT% now? Home Assistant stops and starts once.',
 reasons:{paused:'%PRODUCT% is paused. Press Back to %PRODUCT% first.',not_paused:'%PRODUCT% is not paused.',stop_failed:'Home Assistant could not be stopped, so nothing was changed. Try again in a few minutes.'},
 events:{switch_stuck:'Switching stopped halfway; the app tries again by itself about once an hour. Reason:',pausing:'Switching to the official %LINK%…',paused:'Using the official %HA%',pause_failed:'Switching did not work; nothing changed',resuming:'Going back to %PRODUCT%…',resumed_restarting:'Back on %PRODUCT%',resumed_check_failed:'Back on %PRODUCT%, but Home Assistant reported a configuration problem; press Repair'}},
ko:{title:'공식 %HA%',help:'이 Home Assistant를 Nabu Casa의 공식 %HA%로 전환합니다(예: 공식 화면 확인, Nabu Casa 구독 사용). 돌아올 때까지 %PRODUCT%가 멈춰 서버를 통한 원격 접속·Google·음성을 쓸 수 없습니다. %PRODUCT% 로그인과 설정은 보관됐다가 돌아오면 그대로 복원됩니다. Home Assistant가 한 번 멈췄다 다시 시작합니다.',use:'공식 %HA% 사용',confirmUse:'지금 공식 %HA%로 전환할까요? Home Assistant가 한 번 멈췄다 다시 시작합니다.',
 paused:'Home Assistant가 공식 %HA%를 쓰고 있습니다. %PRODUCT%는 멈춰 있고 로그인과 설정은 보관돼 있습니다.',back:'%PRODUCT%로 돌아가기',backHelp:'%PRODUCT%를 전환 전과 똑같이 되돌립니다. 공식 %LINK%에서 로그인한 정보는 따로 보관됩니다. Home Assistant가 한 번 멈췄다 다시 시작합니다.',confirmBack:'지금 %PRODUCT%로 돌아갈까요? Home Assistant가 한 번 멈췄다 다시 시작합니다.',
 reasons:{paused:'%PRODUCT%가 멈춰 있습니다. 먼저 %PRODUCT%로 돌아가기를 누르세요.',not_paused:'%PRODUCT%는 멈춰 있지 않습니다.',stop_failed:'Home Assistant를 멈추지 못해 아무것도 바꾸지 않았습니다. 몇 분 뒤 다시 시도하세요.'},
 events:{switch_stuck:'전환이 중간에 멈췄습니다. 앱이 약 한 시간마다 스스로 다시 시도합니다. 이유:',pausing:'공식 %LINK%로 전환하는 중…',paused:'공식 %HA% 사용 중',pause_failed:'전환하지 못해 아무것도 바뀌지 않았습니다',resuming:'%PRODUCT%로 돌아가는 중…',resumed_restarting:'%PRODUCT%로 돌아옴',resumed_check_failed:'%PRODUCT%로 돌아왔지만 Home Assistant가 설정 문제를 알렸습니다. 복구를 누르세요'}},
ja:{title:'公式の%HA%',help:'このHome AssistantをNabu Casaの公式%HA%に切り替えます（公式の画面の確認、Nabu Casaのサブスクリプション利用など）。戻すまで%PRODUCT%は止まり、サーバー経由のリモートアクセス・Google・音声は使えません。%PRODUCT%のログインと設定は保管され、戻したときにそのまま使えます。Home Assistantが一度停止して再起動します。',use:'公式の%HA%を使う',confirmUse:'今すぐ公式の%HA%に切り替えますか？Home Assistantが一度停止して再起動します。',
 paused:'Home Assistantは公式の%HA%を使っています。%PRODUCT%は一時停止中で、ログインと設定は保管されています。',back:'%PRODUCT%に戻す',backHelp:'%PRODUCT%を切り替え前とまったく同じ状態に戻します。公式の%LINK%でログインした情報は別に保管されます。Home Assistantが一度停止して再起動します。',confirmBack:'今すぐ%PRODUCT%に戻しますか？Home Assistantが一度停止して再起動します。',
 reasons:{paused:'%PRODUCT%は一時停止中です。先に「%PRODUCT%に戻す」を押してください。',not_paused:'%PRODUCT%は一時停止していません。',stop_failed:'Home Assistantを停止できなかったため何も変更していません。数分後にもう一度お試しください。'},
 events:{switch_stuck:'切り替えが途中で止まりました。アプリが約1時間ごとに自動で再試行します。理由：',pausing:'公式の%LINK%に切り替えています…',paused:'公式の%HA%を使用中',pause_failed:'切り替えられませんでした。何も変わっていません',resuming:'%PRODUCT%に戻しています…',resumed_restarting:'%PRODUCT%に戻りました',resumed_check_failed:'%PRODUCT%に戻りましたが、Home Assistantが設定の問題を報告しました。「修復」を押してください'}}};
const BVT={en:{label:'Basic voice',off:'off (turned off with the Basic voice option under Settings → Apps → Self-hosted Link → Configuration).',own:'not used: your own voice services are set.',
 declined:'off, because the voice services were cleared by hand. To set it up again, turn the Basic voice option off and on again (Settings → Apps → Self-hosted Link → Configuration).',
 installing:'setting up Whisper and Piper on this Home Assistant ({s}). This can take a while; Home Assistant restarts once at the end.',
 ready:'on. Whisper (speech-to-text) and Piper (text-to-speech) run on this Home Assistant; speech is slow and simple.',noVoice:'Piper has no voice for: {l}. For Japanese, turn on enable_japanese in the Piper app options.',
 stopped:'{a} is stopped or removed, so %LINK% voice does not work. Start it again under Settings → Apps, or turn the Basic voice option off.',
 error:'could not be set up yet ({e}); it tries again by itself.',unsupported:'not available on this hardware.',unsupportedMemory:'not set up: this machine has less than 2 GB of memory.',voice_failed:'Whisper and Piper are set up, but %LINK% voice did not start (code: {e}). Check that both apps run under Settings → Apps, then restart Home Assistant.',waiting:'waiting: ',
 errors:{supervisor_unavailable:'Home Assistant Supervisor did not answer',store_unavailable:'the app store could not be read',install_failed:'{a} could not be installed',install_timeout:'installing {a} took too long',options_failed:'{a} could not be configured',start_failed:'{a} could not be started',core_unavailable:'Home Assistant did not answer',not_ready:'the apps did not answer in time',warm_failed:'the voices could not be prepared',check_failed:'Home Assistant rejected the configuration',restart_failed:'Home Assistant could not be restarted',busy_backup:'Home Assistant is busy'},steps:{install:'installing',options:'configuring',start:'starting',ready:'waiting for the apps to answer',warm:'preparing the voices',apply:'restarting Home Assistant'},
 waits:{start:'about to start',link:'waiting for %LINK% to run',shim_update:'waiting for Home Assistant to load the new %LINK% connection',voice_state:'waiting for %LINK% voice to settle',low_disk:'needs about {n} GB of free disk space',busy:'waiting for Home Assistant to finish another task',installing:'downloading',starting:'the apps are still starting'},
 reasons:{shim_update_needed:'Home Assistant has not loaded this app version’s %LINK% connection yet. Try again after it restarts.'}},
ko:{label:'기본 음성',off:'꺼짐(설정 → 앱 → Self-hosted Link → 구성의 기본 음성 옵션으로 끔).',own:'사용 안 함: 직접 설정한 음성 서비스가 있습니다.',
 declined:'꺼짐: 음성 서비스를 직접 비웠습니다. 다시 설정하려면 기본 음성 옵션을 껐다 켜세요(설정 → 앱 → Self-hosted Link → 구성).',
 installing:'이 Home Assistant에 Whisper와 Piper를 설정하는 중({s}). 시간이 걸릴 수 있고, 마지막에 Home Assistant가 한 번 재시작됩니다.',
 ready:'켜짐. Whisper(음성 인식)와 Piper(음성 합성)가 이 Home Assistant에서 동작합니다. 느리고 단순한 음성입니다.',noVoice:'Piper에 음성이 없는 언어: {l}. 일본어는 Piper 앱 옵션에서 enable_japanese를 켜 주세요.',
 stopped:'{a}이(가) 멈췄거나 삭제돼 %LINK% 음성이 동작하지 않습니다. 설정 → 앱에서 다시 시작하거나 기본 음성 옵션을 끄세요.',
 error:'아직 설정하지 못했습니다({e}). 스스로 다시 시도합니다.',unsupported:'이 하드웨어에서는 쓸 수 없습니다.',unsupportedMemory:'설정하지 않음: 이 기기의 메모리가 2 GB보다 적습니다.',voice_failed:'Whisper와 Piper로 설정됐지만 %LINK% 음성이 시작되지 않았습니다(코드: {e}). 설정 → 앱에서 두 앱이 실행 중인지 확인한 뒤 Home Assistant를 재시작하세요.',waiting:'대기 중: ',
 errors:{supervisor_unavailable:'Home Assistant Supervisor가 응답하지 않음',store_unavailable:'앱 스토어를 읽지 못함',install_failed:'{a} 설치 실패',install_timeout:'{a} 설치 시간 초과',options_failed:'{a} 구성 실패',start_failed:'{a} 시작 실패',core_unavailable:'Home Assistant가 응답하지 않음',not_ready:'앱이 제시간에 응답하지 않음',warm_failed:'음성 준비 실패',check_failed:'Home Assistant가 설정을 거부함',restart_failed:'Home Assistant를 재시작하지 못함',busy_backup:'Home Assistant가 다른 작업 중'},steps:{install:'설치',options:'구성',start:'시작',ready:'앱 응답 기다리는 중',warm:'음성 준비',apply:'Home Assistant 재시작'},
 waits:{start:'곧 시작',link:'%LINK%가 동작하기를 기다림',shim_update:'Home Assistant가 새 %LINK% 연결을 불러오기를 기다림',voice_state:'%LINK% 음성 상태가 정리되기를 기다림',low_disk:'디스크 여유 공간이 약 {n} GB 필요합니다',busy:'Home Assistant의 다른 작업이 끝나기를 기다림',installing:'내려받는 중',starting:'앱이 시작되기를 기다림'},
 reasons:{shim_update_needed:'Home Assistant가 아직 이 앱 버전의 %LINK% 연결을 불러오지 않았습니다. 재시작된 뒤 다시 시도하세요.'}},
ja:{label:'基本音声',off:'オフ（「設定→アプリ→Self-hosted Link→構成」の「基本音声」オプションでオフにしています）。',own:'未使用：自分で設定した音声サービスがあります。',
 declined:'オフ（音声サービスの設定が手動で消去されたため）。もう一度設定するには「基本音声」オプションをオフにしてからオンにしてください（「設定→アプリ→Self-hosted Link→構成」）。',
 installing:'このHome AssistantにWhisperとPiperを設定しています（{s}）。時間がかかる場合があり、最後にHome Assistantが一度再起動します。',
 ready:'オン。Whisper（音声認識）とPiper（テキスト読み上げ）がこのHome Assistantで動作しています。処理は遅く、音声も簡素です。',noVoice:'Piperに音声がない言語：{l}。日本語はPiperアプリのオプションでenable_japaneseをオンにしてください。',
 stopped:'{a}が停止または削除されたため、%LINK%音声は動作しません。「設定→アプリ」で再び起動するか、「基本音声」オプションをオフにしてください。',
 error:'まだ設定できていません（{e}）。自動で再試行します。',unsupported:'このハードウェアでは使えません。',unsupportedMemory:'設定していません：このマシンのメモリは2 GB未満です。',voice_failed:'WhisperとPiperに設定されていますが、%LINK%音声が起動しませんでした（コード：{e}）。「設定→アプリ」で両方のアプリが動作しているか確認してから、Home Assistantを再起動してください。',waiting:'待機中：',
 errors:{supervisor_unavailable:'Home Assistant Supervisorが応答しませんでした',store_unavailable:'アプリストアを読み込めませんでした',install_failed:'{a}をインストールできませんでした',install_timeout:'{a}のインストールに時間がかかりすぎました',options_failed:'{a}を構成できませんでした',start_failed:'{a}を起動できませんでした',core_unavailable:'Home Assistantが応答しませんでした',not_ready:'アプリが時間内に応答しませんでした',warm_failed:'音声を準備できませんでした',check_failed:'Home Assistantが設定を拒否しました',restart_failed:'Home Assistantを再起動できませんでした',busy_backup:'Home Assistantが別の処理中です'},steps:{install:'インストール',options:'構成',start:'起動',ready:'アプリの応答待ち',warm:'音声の準備',apply:'Home Assistantの再起動'},
 waits:{start:'まもなく開始',link:'%LINK%の起動待ち',shim_update:'Home Assistantが新しい%LINK%接続を読み込むのを待っています',voice_state:'%LINK%音声の状態が安定するのを待っています',low_disk:'約{n} GBの空きディスク容量が必要です',busy:'Home Assistantの別の処理の完了待ち',installing:'ダウンロード中',starting:'アプリの起動待ち'},
 reasons:{shim_update_needed:'Home Assistantがまだこのバージョンのアプリの%LINK%接続を読み込んでいません。再起動後にもう一度お試しください。'}}};
const lg=ALL[lang]?lang:'en',RAW=JSON.stringify([ALL[lg],MORE[lg],OFF[lg],BVT[lg]]);
const HA_BOTH={en:'Home Assistant Link (called Home Assistant Cloud before 2026.12)',ko:'Home Assistant Link(2026.12 전에는 Home Assistant Cloud)',ja:'Home Assistant Link（2026.12より前はHome Assistant Cloud）'};
let L,M,O,B;
// Fill the names for the era (again when Home Assistant is updated while this page is open).
function setEra(e){era=e==='cloud'||e==='link'?e:null;const c=era==='cloud',N={HA:c?'Home Assistant Cloud':era?'Home Assistant Link':HA_BOTH[lg],LINK:c?'Cloud':'Link',PRODUCT:c?'Self-hosted Cloud':'Self-hosted Link'};
 [L,M,O,B]=JSON.parse(RAW.replace(/%(HA|LINK|PRODUCT)%/g,(_,k)=>N[k]));
 Object.assign(L.reasons,M.reasons,O.reasons,B.reasons);Object.assign(M.events,O.events);
 document.title=N.PRODUCT;$('h1').textContent=N.PRODUCT;
 for(const e of document.querySelectorAll('[data-t]'))e.textContent=L[e.dataset.t]||e.dataset.t;
 // What changed in this app version, in the page language (changes.json).
 const nl=news&&Array.isArray(news[lg])?news[lg]:null;$('#news').hidden=!nl;
 if(nl){$('#news-title').textContent=NEWS_T[lg].replace('{v}',news.version);const ul=$('#news-list');ul.textContent='';
  for(const t of nl){const li=document.createElement('li');li.textContent=t.replace(/%(HA|LINK|PRODUCT)%/g,(_,k)=>N[k]);ul.append(li)}}}
const NEWS_T={en:"What's new in {v}",ko:'{v}에서 바뀐 점',ja:'{v}の変更点'};
const MANAGED={stt:'tcp://core-whisper:10300',tts:'tcp://core-piper:10200'};
// Japanese puts no space between sentences and uses full-width marks.
const JA=lg==='ja',SP=JA?'':' ',COLON=JA?'：':': ',LIST=JA?'、':', ';
function basicLine(b){if(!b)return '';let t=B[b.state]||b.state;
 if(b.state==='installing')t=t.replace('{s}',(B.steps[b.step]||b.step)+(b.waiting?(JA?'、':' — ')+(B.waits[b.waiting]||b.waiting).replace('{n}',b.need_gb||'?'):''));
 else if(b.state==='waiting')t+=B.waits[b.reason]||b.reason||'';
 else if(b.state==='error'){const [c,a]=String(b.error||'-').split(':');t=t.replace('{e}',(B.errors[c]||b.error||'-').replace('{a}',{core_whisper:'Whisper',core_piper:'Piper'}[a]||a||''))}
 else if(b.state==='voice_failed')t=t.replace('{e}',b.voice||'-');
 else if(b.state==='unsupported'&&b.reason==='memory')t=B.unsupportedMemory;
 else if(b.state==='stopped')t=t.replace('{a}',(b.apps||[]).join(LIST));
 else if(b.state==='ready'&&b.no_voice&&b.no_voice.length)t+=SP+B.noVoice.replace('{l}',b.no_voice.map(c=>{try{return new Intl.DisplayNames([lg],{type:'language'}).of(c)||c}catch(_){return c}}).join(LIST));
 return B.label+COLON+t}
document.documentElement.lang=['ko','ja'].includes(lang)?lang:'en';
setEra(era);
const result=$('#result');
function reason(r){const R=L.reasons||{};return R[r]||R.failed+(r?(JA?'（':lg==='ko'?'(':' (')+r+(JA?'）':')'):'')}
function fault(t){result.textContent=t;result.className='err'}
async function post(path,body){result.textContent=L.working;result.className='';for(const b of document.querySelectorAll('button'))b.disabled=true;
 try{const r=await fetch('./'+path,{method:'POST',headers:{'Content-Type':'application/json','X-Setup-Token':token},body:JSON.stringify(body)});const d=await r.json();
  if(r.ok)result.textContent=d.state==='voice_unchanged'?L.noChange:L.working;else fault(reason(d.reason||''))}catch(_){result.textContent=L.working}
 finally{for(const b of document.querySelectorAll('button'))b.disabled=false;setTimeout(load,4000)}}
function kitLine(s){const r=s.recovery||{},K=M.kit,d=v=>new Date(v).toLocaleDateString(lg);let t;
 if(s.paused)t=K.paused+(r.last_success?(JA?'（':lg==='ko'?'(':' (')+K.last.replace('{d}',d(r.last_success))+(JA?'）':')'):'');
 else if(r.last_success)t=r.state==='error'?K.saved.replace('{d}',d(r.last_success)).replace('{e}',K.errors[r.last_error]||r.last_error||'-'):K.ok.replace('{d}',d(r.last_success));
 else t=r.last_error?K.noneErr.replace('{e}',K.errors[r.last_error]||r.last_error):K.none;
 $('#kit').textContent=K.label+COLON+t;$('#kit').hidden=false}
function fact(k,v){const dt=document.createElement('dt'),dd=document.createElement('dd');dt.textContent=k;dd.textContent=v;$('#facts').append(dt,dd)}
// While Home Assistant restarts, the admin check cannot answer and /status is refused: ask again soon.
let loadTimer=0,loadTries=0;
function tone(t){$('#hero').dataset.tone=t}
function loadLater(){tone('idle');$('#summary').textContent=L.checking;clearTimeout(loadTimer);loadTimer=setTimeout(load,Math.min(60000,5000*2**Math.min(loadTries++,4)))}
async function load(){$('#summary').textContent=L.checking;try{const r=await fetch('./status');if(!r.ok){loadLater();return}
 const s=await r.json();loadTries=0;
 const se=s.era==='cloud'||s.era==='link'?s.era:null;if(se!==era)setEra(se);
 const m=s.migration||{},canMove=!s.installed&&m.possible;
 $('#install').hidden=s.installed||canMove||(m.reason&&m.reason!=='no_previous_copy');$('#migrate').hidden=!canMove;
 $('#manage').hidden=!s.installed;$('#voice').hidden=!s.installed;$('#facts').textContent='';$('#official').hidden=!s.installed;
 $('#do-undo').hidden=s.kind!=='migrated';$('#do-remove').hidden=s.kind==='migrated';
 $('#kit').hidden=true;$('#account').hidden=true;
 tone(m.reason&&m.reason!=='no_previous_copy'&&!canMove?'warn':'info');
 if(!s.installed){$('#summary').textContent=canMove||!m.reason||m.reason==='no_previous_copy'?L.notInstalled:reason(m.reason);return}
 kitLine(s);
 const ob=$('#do-official');$('#of-title').textContent=O.title;
 if(s.paused){tone('warn');const pl=s.last||{};$('#summary').textContent=pl.state==='switch_stuck'?O.events.switch_stuck+SP+reason(pl.reason||''):O.paused;$('#manage').hidden=true;$('#voice').hidden=true;$('#rollback').hidden=true;
  $('#of-help').textContent=O.backHelp;ob.textContent=O.back;ob.className='main';ob.dataset.a='back';return}
 $('#of-help').textContent=O.help;ob.textContent=O.use;ob.className='';ob.dataset.a='use';
 const shim=s.shim||{},last=s.last||{},running=shim.state==='running';
 const offline=running&&shim.logged_in===true&&shim.iot_connected===false;
 $('#summary').textContent=!shim.state?M.starting:(!running?(M.states[shim.state]||shim.state):(offline?M.offline:(s.logged_in?M.signedIn:M.signIn)));
 tone(!shim.state?'idle':!running?'error':offline?'warn':s.logged_in?'ok':'info');
 $('#do-portal').textContent=M.portal;$('#portal-help').textContent=M.portalHelp;$('#account').hidden=!(running&&s.logged_in);
 fact(L.shim,M.states[shim.state]||shim.state||'-');
 if(running&&typeof shim.remote_connected==='boolean')fact(M.remote,shim.remote_connected?M.on:M.off);
 fact(L.lastCheck,last.at?(M.events[last.state]||last.state)+' · '+new Date(last.at).toLocaleString(lg):'-');
 fact(L.server,s.server||'-');fact(L.core,s.core||shim.core||'-');
  const u=s.core_update;if(u&&u.state){let k={compatible:'compatible',no_update:'no_update',unchecked:'unchecked',held:'held',held_unknown_entity:'held',skipped_by_owner:'held',released_by_owner:'held',auto_update_on:'held',blocked_installed:'blocked'}[u.state]||'other';if(!(u.at>Date.now()/1000-3600))k='stopped';fact(M.coreUpdate,M.upd[k].replace('{v}',u.latest||''))}
 fact(M.details,[M.app+SP+(s.app||'-'),'shim '+(shim.shim||'-'),shim.reason||'',last.reason||last.why||''].filter(Boolean).join(' · '));
 $('#rollback').hidden=!s.rollback;$('#rb-title').textContent=M.rollbackTitle;$('#rb-help').textContent=M.rollbackHelp;
 $('#do-rollback').textContent=M.rollback.replace('{v}',s.rollback||'');$('#do-rollback').dataset.v=s.rollback||'';
 const basic=s.voice&&s.voice.stt===MANAGED.stt&&s.voice.tts===MANAGED.tts&&!s.voice.tts_ja&&!(s.basic_voice&&s.basic_voice.state==='own');
 // Basic voice is not one of the owner's own services: its fields stay empty.
 const v=basic?{}:(s.voice||{});for(const k of ['stt','tts','tts_ja'])if(document.activeElement!==$('#v-'+k))$('#v-'+k).value=v[k]||'';
 const bv=$('#bv-state');bv.textContent=basicLine(s.basic_voice);bv.hidden=!s.basic_voice;
 const own=$('#v-own');if(!own.dataset.seen){own.dataset.seen='1';own.open=!!(s.voice&&!basic)}
 const vs=shim.voice||'off';$('#v-state').textContent=vs==='on'?L.voiceOn:(vs==='off'?L.voiceOff:L.voiceUnavailable+(basic?'':(JA?'。':' — ')+(vs==='unavailable:settings_invalid'?L.voiceBadSettings:L.voiceNeedsUpdate)));
}catch(_){loadLater()}}
for(const b of document.querySelectorAll('.vcheck'))b.onclick=async()=>{const k=b.dataset.k,out=$('#v-probe');out.textContent=L.checking;out.className='';
 try{const r=await fetch('./voice/check',{method:'POST',headers:{'Content-Type':'application/json','X-Setup-Token':token},body:JSON.stringify({uri:$('#v-'+k).value.trim(),kind:k==='stt'?'stt':'tts'})});const d=await r.json();
  out.textContent=b.previousElementSibling.textContent.trim()+COLON+(r.ok?L.probe[d.state]||d.state:reason(d.reason==='bad_voice'?'bad_voice_uri':d.reason||''));out.className=r.ok&&d.state==='ok'?'':'err'}catch(_){out.textContent=reason('bad_voice_uri');out.className='err'}};
$('#do-voice').onclick=()=>post('voice',{stt:$('#v-stt').value.trim(),tts:$('#v-tts').value.trim(),tts_ja:$('#v-tts_ja').value.trim()});
$('#do-install').onclick=async()=>{const f=$('#file').files[0];if(!f||f.size>65536){fault(reason('not_connection_file'));return}
 try{await post('install',JSON.parse(await f.text()))}catch(_){fault(reason('not_connection_file'))}};
// Only a one-time account page address: https, no query or fragment, path ending in /portal/enter/<43 characters>.
function portalAddress(v){try{const u=new URL(v),p=u.pathname,i=p.lastIndexOf('/portal/enter/');
 return u.protocol==='https:'&&u.href===u.origin+p&&i>=0&&/^[A-Za-z0-9_-]{43}$/.test(p.slice(i+14))?u.href:''}catch(_){return ''}}
// The account page follows this page's theme and names: a hint in the fragment of the checked address
// (never sent to the server, never in the query).
function portalHint(u){const t=document.documentElement.dataset.theme,dark=t?t==='dark':!!(window.matchMedia&&matchMedia('(prefers-color-scheme: dark)').matches);
 return u+'#theme='+(dark?'dark':'light')+(era?'&name='+era:'')}
// The browser blocked the new tab (Safari, the iOS app): a plain link instead, valid for 60 seconds.
function portalLink(u){const a=document.createElement('a');a.href=u;a.target='_blank';a.rel='noopener noreferrer';a.textContent=M.portalLink;
 a.onclick=()=>setTimeout(()=>{result.textContent=''},0);result.textContent='';result.className='';result.append(a);setTimeout(()=>{if(a.isConnected)result.textContent=''},60000)}
$('#do-portal').onclick=async()=>{const b=$('#do-portal');b.disabled=true;result.textContent='';
 // Open a blank tab in the click itself (not blocked as a popup after the round trip), then send it to
 // the one-time sign-in address of the server's account page (the shim's selfhost/portal_link).
 let w=null;try{w=window.open('','_blank');if(w)w.opener=null}catch(_){w=null}
 const fail=r=>{try{if(w)w.close()}catch(_){}fault(reason(r))};
 try{const r=await fetch('./portal',{method:'POST',headers:{'Content-Type':'application/json','X-Setup-Token':token},body:'{}'});const d=await r.json();
  const a=r.ok?portalAddress(d.url):'';if(!a)fail(d.reason||'portal_unavailable');else{const u=portalHint(a);if(w&&!w.closed)w.location.replace(u);else portalLink(u)}}
 catch(_){fail('portal_unavailable')}finally{b.disabled=false}};
$('#do-repair').onclick=()=>post('repair',{});
$('#do-remove').onclick=()=>{if(confirm(L.confirmRemove))post('remove',{})};
$('#do-migrate').onclick=()=>post('migrate',{});
$('#do-rollback').onclick=()=>{const v=$('#do-rollback').dataset.v;if(v&&confirm(M.confirmRollback.replace('{v}',v)))post('rollback',{})};
$('#do-undo').onclick=()=>{if(confirm(L.confirmUndo))post('undo',{})};
async function waitBack(){for(let i=0;i<72;i++){await new Promise(r=>setTimeout(r,5000));try{const r=await fetch('./status');if(r.ok){load();return}}catch(_){}}load()}
$('#do-official').onclick=()=>{const back=$('#do-official').dataset.a==='back';if(confirm(back?O.confirmBack:O.confirmUse))post(back?'selfhosted':'official',{}).then(waitBack)};
load();
</script></html>"""


# For the small pages below: English, or the one language Home Assistant is shown in.
ONE_LANGUAGE = """<script>let l='';try{l=window.parent.document.querySelector('home-assistant').hass.language||''}catch(_){}
l=(l||navigator.language||'en').slice(0,2);
if(l==='ko'||l==='ja')for(const p of document.querySelectorAll('p'))p.hidden=p.lang!==l</script>"""

# Shown instead of the page while the admin check cannot read Home Assistant's
# users (Core starting): no token, and it loads the page again by itself.
CHECKING_PAGE = """<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="refresh" content="5">
<title>Self-hosted Link</title><style>:root{color-scheme:light dark}body{font:16px/1.5 system-ui,sans-serif;margin:0;padding:15vh 16px;text-align:center}</style></head>
<body><p lang="en">Checking…</p><p lang="ko" hidden>확인 중…</p><p lang="ja" hidden>確認中…</p>
""" + ONE_LANGUAGE + "</body></html>"


# Shown when someone who is not an administrator opens the page by its address.
ADMIN_PAGE = """<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Self-hosted Link</title><style>:root{color-scheme:light dark}body{font:16px/1.5 system-ui,sans-serif;margin:0;padding:15vh 16px;text-align:center}</style></head>
<body><p lang="en">Only a Home Assistant administrator can open this page.</p>
<p lang="ko" hidden>Home Assistant 관리자만 이 화면을 열 수 있습니다.</p>
<p lang="ja" hidden>この画面を開けるのはHome Assistantの管理者だけです。</p>
""" + ONE_LANGUAGE + "</body></html>"


def render_page(token: str, era: str | None, news: dict | None = None) -> str:
    """The page with its era ('cloud', 'link' or None), this version's changes and setup token.

    One pass, so an inserted value is never read as another placeholder; "<" is escaped so
    no text can close the script.
    """
    values = {"ERA_JSON": json.dumps(era), "NEWS_JSON": json.dumps(news, ensure_ascii=False),
              "TOKEN": json.dumps(token)}
    values = {key: value.replace("<", "\\u003c") for key, value in values.items()}
    return re.sub(r"ERA_JSON|NEWS_JSON|TOKEN", lambda match: values[match[0]], PAGE)


def portal_link(command=None) -> dict:
    """A one-time sign-in address of the Link server's account page.

    Asks the shim's admin-only selfhost/portal_link command (shim 1.8.0) as the
    Supervisor; the caller already passed the ingress admin check. The address
    is valid for 60 seconds and used once; nothing is stored.
    """
    try:
        answer = (command or core_command)({"type": "selfhost/portal_link"})
    except Exception:  # noqa: BLE001 - signed out, an older shim or Core restarting
        raise Refused("portal_unavailable") from None
    url = answer.get("url") if isinstance(answer, dict) else None
    if (not isinstance(url, str) or not url.startswith("https://") or "/portal/enter/" not in url
            or len(url) > 2048):
        raise Refused("portal_unavailable")
    return {"url": url}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, code: int, body, html: bool = False) -> None:
        data = body.encode() if html else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "text/html; charset=utf-8" if html else "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy",
                         "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
                         "connect-src 'self'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.client_address[0] != INGRESS_PEER:
            return self.reply(403, {"reason": "ingress_only"})
        if self.path not in ("/", "/status"):
            return self.reply(404, {"reason": "not_found"})
        # The page carries the action token and the status names the server: admins only, as for actions.
        admin = self.server.admin(self.headers.get_all("X-Remote-User-Id", []))
        if admin is None and self.path == "/":
            # Home Assistant's user list could not be read (Core starting): ask again shortly.
            return self.reply(503, CHECKING_PAGE, html=True)
        if admin is not True and self.path == "/":
            return self.reply(403, ADMIN_PAGE, html=True)
        if admin is not True:
            return self.reply(403, {"reason": "admin_required"})
        if self.path == "/":
            news = changes.page(changes.entry(self.server.manager.app_version))
            return self.reply(200, render_page(self.server.token, self.server.manager.era(), news), html=True)
        if self.path == "/status":
            return self.reply(200, self.server.manager.summary())
        return self.reply(404, {"reason": "not_found"})

    def do_POST(self):
        if (self.client_address[0] != INGRESS_PEER
                or self.path not in ("/install", "/repair", "/remove", "/migrate", "/undo", "/voice", "/voice/check",
                                     "/rollback", "/official", "/selfhosted", "/portal")
                or self.headers.get_all("X-Setup-Token", []) != [self.server.token]):
            return self.reply(403, {"reason": "ingress_only"})
        if self.server.admin(self.headers.get_all("X-Remote-User-Id", [])) is not True:
            return self.reply(403, {"reason": "admin_required"})
        try:
            if (len(self.headers.get_all("Content-Length", [])) != 1 or self.headers.get("Transfer-Encoding")
                    or self.headers.get_content_type() != "application/json"):
                raise Refused("bad_request")
            try:
                length = int(self.headers["Content-Length"])
            except ValueError:
                raise Refused("bad_request") from None
            if not 0 < length <= MAX_BODY:
                raise Refused("not_connection_file")
            self.connection.settimeout(15)
            body = self.rfile.read(length)
            manager = self.server.manager
            if self.path == "/install":
                result = manager.install(body)
            elif self.path == "/repair":
                result = manager.repair()
            elif self.path == "/migrate":
                result = manager.migrate()
            elif self.path == "/undo":
                result = manager.undo()
            elif self.path == "/rollback":
                result = manager.rollback()
            elif self.path == "/official":
                result = manager.use_official()
            elif self.path == "/selfhosted":
                result = manager.back_to_selfhosted()
            elif self.path == "/portal":
                result = portal_link()
            elif self.path in ("/voice", "/voice/check"):
                try:
                    request = json.loads(body)
                except (UnicodeError, ValueError, RecursionError):
                    raise Refused("bad_voice") from None
                if not isinstance(request, dict):
                    raise Refused("bad_voice")
                if self.path == "/voice":
                    result = manager.set_voice({k: v for k, v in request.items() if v} or None)
                else:
                    if request.get("kind") not in ("stt", "tts"):
                        raise Refused("bad_voice")
                    try:
                        result = {"state": probe_voice(request.get("uri"), request["kind"])}
                    except ValueError:
                        raise Refused("bad_voice") from None
            else:
                result = manager.remove()
        except Refused as err:
            return self.reply(400, {"reason": err.reason})
        except Exception:  # noqa: BLE001 - internal errors (a damaged file, for example) are not request errors
            LOG.exception("Action failed")
            return self.reply(500, {"reason": "failed"})
        return self.reply(200, result)


class Server(ThreadingHTTPServer):
    daemon_threads = True
    # True, False, or None when the user list could not be read.
    admin = staticmethod(AdminCheck().check)


def watch(manager: Manager, stop: threading.Event) -> None:
    stop.wait(60)
    while not stop.is_set():
        try:
            event = manager.tick()
            LOG.info("watch: %s", event.get("state"))
            started = manager.fast_app_update(event)
            if started:
                LOG.info("Link is down; installing Self-hosted Link %s now", started)
        except Exception:  # noqa: BLE001 - keep watching
            LOG.exception("watch pass failed")
        stop.wait(INTERVAL)


# While Basic voice is being set up, look again this soon (seconds).
VOICE_SOON = 30


def watch_basic_voice(manager: Manager, stop: threading.Event) -> None:
    """Set up Basic voice when the home has no voice; its own thread, so a long
    download never delays the watch that keeps Link working."""
    stop.wait(120)
    while not stop.is_set():
        soon = False
        try:
            soon = manager.basic_voice.run()
        except Exception:  # noqa: BLE001 - keep going; Link does not depend on it
            LOG.exception("basic voice pass failed")
        stop.wait(VOICE_SOON if soon else INTERVAL)


# How often to ask Home Assistant to look for new Core and OS versions. Supervisor
# itself looks only once a day; looking hourly lets the update check below see a
# new release within the hour.
VERSION_REFRESH_SECONDS = 3600
CORE_UPDATE_ENTITY = "update.home_assistant_core_update"


def refresh_versions(supervisor) -> None:
    # A requested (not scheduled) refresh of the Core update entity makes Home
    # Assistant ask Supervisor to reload its version information.
    supervisor.call_service("homeassistant", "update_entity", {"entity_id": CORE_UPDATE_ENTITY})


def guard_updates(manager: Manager, gate: Gate, stop: threading.Event) -> None:
    """Check each Core update Home Assistant offers before the owner installs it."""
    stop.wait(90)
    refreshed = float("-inf")
    while not stop.is_set():
        if time.monotonic() - refreshed >= VERSION_REFRESH_SECONDS:
            refreshed = time.monotonic()
            try:
                refresh_versions(gate.supervisor)
                LOG.info("Asked Home Assistant to look for new versions")
                stop.wait(30)  # let Supervisor fetch the version list first
            except Exception as err:  # noqa: BLE001 - Supervisor's daily check still runs
                # Usually Home Assistant is restarting; try again on a later pass.
                refreshed -= VERSION_REFRESH_SECONDS - INTERVAL
                LOG.info("Could not ask Home Assistant to look for new versions (%s)", err)
        try:
            if manager.installed():
                result = gate.run()
                if result.get("state") not in ("no_update", "compatible"):
                    LOG.info("update check: %s %s", result.get("latest"), result.get("state"))
        except Exception:  # noqa: BLE001 - keep checking
            LOG.exception("update check failed")
        stop.wait(INTERVAL)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    here = Path(__file__).resolve().parent
    supervisor = Supervisor()
    manager = Manager(Path("/homeassistant"), here / "shim", Path("/data"), supervisor,
                      os.environ.get("SELFHOST_APP_VERSION", "dev"))
    try:
        supervisor.keep_running()
    except Exception:  # noqa: BLE001
        LOG.warning("Could not enable start on boot, watchdog and auto update")
    stop = threading.Event()
    threading.Thread(target=watch, args=(manager, stop), daemon=True).start()
    threading.Thread(target=watch_basic_voice, args=(manager, stop), name="selfhost_basic_voice", daemon=True).start()
    if Gate is not None:
        try:
            gate = Gate(supervisor, Path("/data"), os.environ.get("SELFHOST_APP_VERSION", "dev"),
                        failed=manager.failed_versions,
                        server=lambda: (manager.shim_status() or {}).get("server_snitun"))
            threading.Thread(target=guard_updates, args=(manager, gate, stop), daemon=True).start()
        except Exception:  # noqa: BLE001 - the watch still runs
            LOG.exception("Update check unavailable")
    server = Server(("0.0.0.0", 8099), Handler)
    server.token = secrets.token_urlsafe(32)
    server.manager = manager
    server.serve_forever()


if __name__ == "__main__":
    main()
