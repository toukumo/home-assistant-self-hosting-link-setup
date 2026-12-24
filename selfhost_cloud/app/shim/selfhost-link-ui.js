// Self-hosted Link wording for Home Assistant's own Link screens.
//
// Served by the Self-hosted Link shim (custom_components/cloud) and loaded by
// the Home Assistant frontend as an extra module. Home Assistant serves this
// file to anyone who asks, so it holds UI text only: no addresses, accounts,
// keys or other secrets.
//
// What it changes (Home Assistant 2026.10 to 2026.12, Link or Cloud wording):
// - Account card: "Self-hosted Link account" title, an honest Subscription
//   line, no account.nabucasa.com buttons, no "Thank you"/funding text, and
//   the "is ready" text names the own server. "Manage account" is replaced by
//   a button that opens the server's own account page, already signed in
//   (shim 1.8.0, selfhost_portal.py; administrators only, hidden otherwise).
// - Remote access: no external activation switch (the server has no account
//   portal), no custom domain tip, no nabucasa.com links, and the address text
//   names the own server (an action bar left empty is hidden too).
// - Backups: the Nabu Casa sentence and its support link.
// - Setup guide and voice assistants page: no Amazon Alexa (not offered), and
//   the Google hint explains how this product is linked. Google is named as
//   the screen itself names it (Google Assistant or Google Home).
// - Signed out (shim 1.10.0): the start page and sign-in form speak of the
//   Self-hosted Link account, with no trial, partner note or funding text.
//   Accounts come from the server administrator, so every "Start free trial"
//   link goes to sign in (or is hidden next to a sign-in button), the register
//   page sends you to sign in, and the voice wizard's sign-up step becomes
//   sign in. The "forgot" button opens the server's own reset page (address
//   from the shim), or is hidden when the shim has none.
// - Webhooks, companion app, WebRTC, voice pages, the onboarding dialog, the
//   settings dashboard row and the "other Home Assistant" dialog: no
//   nabucasa.com help links, no subscription or Nabu Casa sentences, no Alexa.
// - Names (shim 1.12.0): the texts say Cloud / Self-hosted Cloud on a Core
//   before 2026.12 (as Home Assistant's own screens do) and Link from 2026.12.
//   The account and reset pages open with a #theme=…&name=… hint so they
//   match Home Assistant's dark mode and wording.
// - Release notes (shim 1.13.3): Supervisor keeps one changelog for everyone, so
//   the app's holds English, Korean and Japanese. The update window and the
//   app's Changelog dialog show only the language Home Assistant is shown in.
//
// Rules: never throw into Home Assistant, never evaluate code, no network use
// except two Home Assistant websocket commands through hass.callWS:
// selfhost/portal_link (only when "Manage account" is shown or pressed) and
// selfhost/link_info (once, when a sign-in form is shown), change nothing
// when an expected element or text is missing
// (fail open), and only run on the Link components listed at the bottom: each
// hook runs right after that component renders, so there is no page-wide
// observer and no polling. A component a Home Assistant version lacks is
// simply never adapted.
(() => {
  const INSTALLED = Symbol.for('selfhost-link-ui.v1');
  if (window[INSTALLED]) return;
  window[INSTALLED] = true;

  const HIDE = 'data-selfhost-hidden';
  const STYLE = 'data-selfhost-link-ui';
  const ACCOUNT_PORTAL = 'https://account.nabucasa.com';
  const ASSISTANTS = '/config/voice-assistants/assistants?historyBack=1';
  const K = 'ui.panel.config.cloud.account.';

  const TEXT = {
    en: {
      account: '{product} account',
      logo: '{product}',
      subscription: 'Self-hosted, no subscription needed',
      ready: 'Your {product} server provides these features. Set them up now, or come back any time.',
      featuresIntro: 'Reach your home from anywhere, use voice, store a backup and more, through your own {product} server.',
      backupInfo: 'You can store an encrypted Home Assistant backup on your {product} server.',
      address: 'Your instance will be available at your {product} address.',
      noAccess: 'Your {short} server stores only the encrypted backup. Keep your encryption key safe.',
      google: 'To start using {google}, open the Google Home app, tap Add, then Works with Google Home, ' +
        'choose the service your {short} server administrator set up (its name may start with "[test]"), and sign in ' +
        'with your {product} account.',
      googleOn: '{google} linked',
      googleOff: 'Control your home with {google}',
      voiceHelper: 'Google and Home Assistant voice',
      voiceBody: 'Talk to your home your way with Assist. You can also add {google}.',
      manage: 'Manage account',
      openLink: 'Open your {short} account page (this link works once, for 60 seconds)',
      startTitle: 'Your home, through your own {short} server',
      startLead: '{product} connects this Home Assistant to a {short} server that you or your administrator runs: ' +
        'remote access, voice, an off-site backup and {google}.',
      noAccount: 'No account yet? Your {product} server administrator creates it.',
      signInLead: 'Sign in with your {product} account.',
      googleTitle: '{google} made simple',
      googleBody: 'Control every device with your Google speakers and displays, linked through your own {short} server.',
      remoteBody: 'Secure remote access to your home through your own {short} server.',
      assistantsBody: 'Control your Home Assistant devices from any {google} device.',
      features: 'Access your system away from home. Control your home with {google}.',
      voiceSub: 'Text-to-speech and speech-to-text for Assist through your {short} server',
      sttInfo: 'Assist uses this to understand your voice. {product} sends the speech to your home\'s own voice services.',
      cloudhook: 'When you set up the Home Assistant app, it registers a webhook automatically. With {product} ' +
        'that becomes a cloudhook, a unique secret URL on your own {short} server.',
      cloudhooks: 'The Home Assistant app creates one of these automatically for each device you connect. With ' +
        '{product} they become cloudhooks on your {short} server, so your phone can send location and sensor ' +
        'updates home from anywhere.',
      otherHome: 'Another Home Assistant is signed in to this {product} account. An account can be used by one ' +
        'Home Assistant at a time. If you sign in here, the other one is disconnected from {short} and has to sign in ' +
        'again on that Home Assistant.',
      otherBackup: 'The {short} backup on your server may be replaced if you continue. You can download it first on your ' +
        '{short} account page.',
    },
    ko: {
      account: '{product} 계정',
      logo: '{product}',
      subscription: '셀프 호스팅, 구독 필요 없음',
      ready: '{product} 서버가 이 기능들을 제공합니다. 지금 설정하거나 나중에 언제든 다시 설정하세요.',
      featuresIntro: '직접 운영하는 {product} 서버로 어디서든 집에 접속하고, 음성을 쓰고, 백업을 보관하는 등 다양한 기능을 쓸 수 있습니다.',
      backupInfo: '암호화된 Home Assistant 백업을 {product} 서버에 보관할 수 있습니다.',
      address: '{product} 주소로 Home Assistant에 접속할 수 있게 됩니다.',
      noAccess: '{short} 서버에는 암호화된 백업만 저장됩니다. 암호화 키를 안전하게 보관하세요.',
      google: '{google}{eul} 쓰려면 Google Home 앱에서 추가 → Google Home과 호환을 누르고, {short} 서버 관리자가 ' +
        '만든 서비스(이름 앞에 "[test]"가 붙을 수 있음)를 골라 {product} 계정으로 로그인하세요.',
      googleOn: '{google} 연결됨',
      googleOff: '{google}{ro} 집 제어',
      voiceHelper: 'Google 및 Home Assistant 음성',
      voiceBody: 'Assist를 통해 원하는 방식으로 집과 대화하고, {google}도 추가할 수 있습니다.',
      manage: '계정 관리',
      openLink: '{short} 계정 페이지 열기(이 링크는 60초 동안 한 번만 쓸 수 있음)',
      startTitle: '직접 운영하는 {short} 서버로 연결되는 집',
      startLead: '{product}는 이 Home Assistant를 본인이나 관리자가 운영하는 {short} 서버에 연결합니다. ' +
        '원격 접속, 음성, 외부 백업, {google} 연동을 쓸 수 있습니다.',
      noAccount: '아직 계정이 없나요? 계정은 {product} 서버 관리자가 만듭니다.',
      signInLead: '{product} 계정으로 로그인하세요.',
      googleTitle: '간편한 {google} 연동',
      googleBody: 'Google 스피커와 디스플레이로 모든 기기를 제어합니다. 연결은 직접 운영하는 {short} 서버를 거칩니다.',
      remoteBody: '직접 운영하는 {short} 서버를 통해 어디서든 안전하게 집에 접속합니다.',
      assistantsBody: '{google} 기기로 Home Assistant 기기를 제어합니다.',
      features: '밖에서도 시스템에 접속하고, {google}{ro} 집을 제어하세요.',
      voiceSub: '{short} 서버를 통한 Assist 음성 합성과 음성 인식',
      sttInfo: 'Assist가 음성 명령을 알아듣는 데 씁니다. {product}는 음성을 집의 음성 서비스로 보냅니다.',
      cloudhook: 'Home Assistant 앱을 설정하면 웹훅이 자동으로 등록됩니다. {product}에서는 이 웹훅이 ' +
        '직접 운영하는 {short} 서버의 고유한 비밀 URL인 클라우드훅이 됩니다.',
      cloudhooks: 'Home Assistant 앱은 연결한 기기마다 이런 웹훅을 자동으로 만듭니다. {product}에서는 ' +
        '{short} 서버의 클라우드훅이 되어, 휴대전화가 어디서든 위치와 센서 정보를 집으로 보낼 수 있습니다.',
      otherHome: '다른 Home Assistant가 이 {product} 계정으로 로그인해 있습니다. 한 계정은 한 번에 ' +
        'Home Assistant 하나에서만 쓸 수 있습니다. 여기서 로그인하면 다른 쪽은 {short} 연결이 끊기고, 그 Home Assistant에서 ' +
        '다시 로그인해야 합니다.',
      otherBackup: '계속하면 서버에 있는 {short} 백업을 덮어쓸 수 있습니다. 먼저 {short} 계정 페이지에서 내려받아 둘 수 있습니다.',
    },
    ja: {
      account: '{product}アカウント',
      logo: '{product}',
      subscription: 'セルフホスト（サブスクリプション不要）',
      ready: '{product}サーバーがこれらの機能を提供します。今すぐ設定するか、いつでも後から設定できます。',
      featuresIntro: '自分の{product}サーバーで、どこからでも家にアクセスしたり、音声を使ったり、バックアップを保管したりできます。',
      backupInfo: '暗号化されたHome Assistantのバックアップを{product}サーバーに保管できます。',
      address: 'Home Assistantは{product}のアドレスで利用できるようになります。',
      noAccess: '{short}サーバーには暗号化されたバックアップだけが保存されます。暗号化キーは安全に保管してください。',
      google: '{google}を使うには、Google Homeアプリで「追加→Google Homeと連携」を開き、{short}サーバーの' +
        '管理者が用意したサービス（名前の先頭に「[test]」が付くことがあります）を選んで、{product}アカウントでログインしてください。',
      googleOn: '{google}連携済み',
      googleOff: '{google}で家を操作',
      voiceHelper: 'GoogleとHome Assistantの音声',
      voiceBody: 'Assistを使って、好きな方法で家と話せます。{google}も追加できます。',
      manage: 'アカウントの管理',
      openLink: '{short}アカウントページを開く（このリンクは60秒間、一度だけ使えます）',
      startTitle: '自分の{short}サーバーでつながる家',
      startLead: '{product}は、このHome Assistantを自分または管理者が運用する{short}サーバーにつなぎます。' +
        'リモートアクセス、音声、オフサイトバックアップ、{google}が使えます。',
      noAccount: 'アカウントがまだない場合は、{product}サーバーの管理者が作成します。',
      signInLead: '{product}アカウントでログインしてください。',
      googleTitle: '{google}を簡単に',
      googleBody: 'Googleのスピーカーやディスプレイですべてのデバイスを操作できます。連携は自分の{short}サーバーを経由します。',
      remoteBody: '自分の{short}サーバー経由で、どこからでも安全に家にアクセスできます。',
      assistantsBody: '{google}対応デバイスからHome Assistantのデバイスを操作できます。',
      features: '外出先からシステムにアクセスし、{google}で家を操作できます。',
      voiceSub: '{short}サーバー経由のAssist用テキスト読み上げと音声認識',
      sttInfo: 'Assistが音声コマンドを理解するために使います。{product}は音声を自宅の音声サービスに送ります。',
      cloudhook: 'Home Assistantアプリを設定すると、Webhookが自動で登録されます。{product}では、' +
        'これが自分の{short}サーバー上の固有の秘密URL（クラウドフック）になります。',
      cloudhooks: 'Home Assistantアプリは接続したデバイスごとにこのWebhookを自動で作成します。{product}では' +
        '{short}サーバー上のクラウドフックになり、スマートフォンがどこからでも位置情報やセンサー情報を家に送れます。',
      otherHome: '別のHome Assistantがこの{product}アカウントでログインしています。1つのアカウントを同時に' +
        '使えるのは1台のHome Assistantだけです。ここでログインすると、もう一方は{short}から切断され、その' +
        'Home Assistantでもう一度ログインする必要があります。',
      otherBackup: '続けると、サーバー上の{short}バックアップが置き換わることがあります。先に{short}アカウントページで' +
        'ダウンロードできます。',
    },
  };

  function texts(hass) {
    const language = String(hass?.language || hass?.locale?.language || 'en').split('-')[0];
    const table = TEXT[language] || TEXT.en;
    // Name the Google service the way this Home Assistant's own Google card
    // does ("Google Assistant" before 2026.12, "Google Home" from 2026.12).
    const google = localize(hass, `${K}google.title`) || 'Google Home';
    const result = {googleName: google};
    // Home Assistant's own name for the feature: Cloud before 2026.12, Link from it.
    const short = era(hass) === 'cloud' ? 'Cloud' : 'Link';
    const fill = {google, ...koreanParticles(google), short, product: `Self-hosted ${short}`};
    for (const [name, value] of Object.entries(table)) {
      result[name] = value.replace(/\{(google|eul|ro|short|product)\}/g, (match, key) => fill[key]);
    }
    return result;
  }

  // 'cloud' for a Core before 2026.12 (betas and dev builds too), otherwise (also unknown) 'link'.
  function era(hass) {
    const version = coreVersion(hass);
    return version && Number(version[1]) * 100 + Number(version[2]) < 202612 ? 'cloud' : 'link';
  }

  function coreVersion(hass) {
    return /^(\d{4})\.(\d{1,2})(?!\d)/.exec(String(hass?.config?.version || ''));
  }

  // Theme and name hints for the server's account page, in the fragment (never sent to the server).
  // An unknown Core version sends no name, so the page keeps its combined wording.
  function pageHints(hass) {
    const theme = `theme=${hass?.themes?.darkMode ? 'dark' : 'light'}`;
    return coreVersion(hass) ? `${theme}&name=${era(hass)}` : theme;
  }

  // Korean object (을/를) and direction (으로/로) particles for a name.
  // "Google Home" ends in a consonant sound; "Google Assistant" (트) and
  // "Google 어시스턴트" end in a vowel sound.
  function koreanParticles(name) {
    const last = name.trim().slice(-1);
    const code = last.charCodeAt(0);
    let batchim;
    if (code >= 0xac00 && code <= 0xd7a3) {
      const final = (code - 0xac00) % 28;
      batchim = final === 0 ? 'none' : final === 8 ? 'rieul' : 'other';
    } else {
      batchim = /(home|m|n|ng)$/i.test(name.trim()) ? 'other' : /l$/i.test(name.trim()) ? 'rieul' : 'none';
    }
    return {
      eul: batchim === 'none' ? '를' : '을',
      ro: batchim === 'other' ? '으로' : '로',
    };
  }

  // The exact text Home Assistant shows for a key in the current language, or ''.
  function localize(hass, key) {
    try {
      const value = hass?.localize?.(key);
      return typeof value === 'string' && value && value !== key ? value.trim() : '';
    } catch (err) {
      return '';
    }
  }

  function style(root, css) {
    if (root.querySelector(`style[${STYLE}]`)) return;
    const element = document.createElement('style');
    element.setAttribute(STYLE, '');
    element.textContent = `[${HIDE}]{display:none!important}${css}`;
    root.append(element);
  }

  function hide(element, hidden = true) {
    if (element && element.hasAttribute(HIDE) !== hidden) element.toggleAttribute(HIDE, hidden);
  }

  // Lit keeps one text node per binding between its comment markers. Editing
  // that node (never replacing it) keeps the markers, so later renders still work.
  function setText(holder, value) {
    if (!holder || !value) return;
    const nodes = [...holder.childNodes].filter(node => node.nodeType === Node.TEXT_NODE && node.data.trim());
    if (nodes.length === 1 && nodes[0].data.trim() !== value) nodes[0].data = value;
  }

  // Replace a whole localized sentence wherever it is a text node of root.
  function replaceText(root, original, value, limit = 3000) {
    if (!original || !value || original === value) return;
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    for (let node = walker.nextNode(), seen = 0; node && seen < limit; node = walker.nextNode(), seen++) {
      if (node.data.trim() === original) node.data = node.data.replace(original, value);
    }
  }

  // The list row whose headline is exactly the localized text of key.
  function rowByHeadline(root, hass, key) {
    const wanted = localize(hass, key);
    if (!wanted) return null;
    for (const headline of root.querySelectorAll('[slot="headline"]')) {
      if (headline.textContent.trim() === wanted) {
        return headline.closest('ha-list-item-switch, ha-list-item-base, ha-list-item-button') || null;
      }
    }
    return null;
  }

  const ACCOUNT_LINKS = `ha-button[href^="${ACCOUNT_PORTAL}"]`;
  const PORTAL = 'data-selfhost-portal';
  const PORTAL_COMMAND = 'selfhost/portal_link';
  // One availability check per page load (again after 10 minutes when it said no).
  const portalState = {available: null, checking: null, checkedAt: 0};
  const portalHass = new WeakMap();
  const recentlyRefused = () => portalState.available === false && Date.now() - portalState.checkedAt < 600000;

  function portalAvailable(hass) {
    if (portalState.available === true) return Promise.resolve(true);
    if (portalState.checking) return portalState.checking;
    if (recentlyRefused()) return Promise.resolve(false);
    portalState.checking = Promise.resolve()
      .then(() => hass.callWS({type: PORTAL_COMMAND, check: true}))
      .then(result => result?.available === true, () => false)
      .then(ok => {
        Object.assign(portalState, {available: ok, checkedAt: Date.now(), checking: null});
        return ok;
      });
    return portalState.checking;
  }

  // Only a one-time address of the server's account page: https, no query or
  // fragment, path ending in /portal/enter/ plus the 43-character code.
  function portalAddress(value) {
    try {
      const url = new URL(value);
      const path = url.pathname, at = path.lastIndexOf('/portal/enter/');
      // origin + path equals the whole address only without query, fragment or user info.
      if (url.protocol !== 'https:' || url.href !== url.origin + path || at < 0) return '';
      return /^[A-Za-z0-9_-]{43}$/.test(path.slice(at + 14)) ? url.href : '';
    } catch (err) {
      return '';
    }
  }

  // When the browser blocked the new tab (Safari, the iOS app): a plain link in
  // place, valid for 60 seconds.
  function portalFallback(button, hass, address) {
    const actions = button.parentElement;
    if (!actions) return;
    actions.querySelector(`[${PORTAL}-link]`)?.remove();
    const link = document.createElement('a');
    link.setAttribute(`${PORTAL}-link`, '');
    link.href = address;
    link.target = '_blank';
    link.rel = 'noopener noreferrer';
    link.textContent = texts(hass).openLink;
    link.style.cssText = 'align-self:center;padding:0 8px;color:var(--primary-color)';
    link.addEventListener('click', () => setTimeout(() => link.remove(), 0));
    actions.insertBefore(link, button);
    setTimeout(() => link.remove(), 60000);
  }

  // Open a blank tab right in the click (so it is not blocked as a popup after
  // the round trip), then ask the shim for a one-time sign-in address and send
  // the tab there. Any failure closes the tab and hides the button again (fail
  // open: the card stays as it was).
  function openPortal(button) {
    const hass = portalHass.get(button);
    if (!hass || button.hasAttribute('disabled')) return;
    button.setAttribute('disabled', '');
    let tab = null;
    try {
      tab = window.open('', '_blank');
      if (tab) tab.opener = null;
    } catch (err) {
      tab = null;
    }
    Promise.resolve()
      .then(() => hass.callWS({type: PORTAL_COMMAND}))
      .then(result => {
        const checked = portalAddress(result?.url);
        if (!checked) throw new Error('no address');
        const address = `${checked}#${pageHints(hass)}`;
        if (tab && !tab.closed) tab.location.replace(address);
        else portalFallback(button, hass, address);
      })
      .catch(() => {
        try {
          tab?.close();
        } catch (err) {
          // already gone
        }
        Object.assign(portalState, {available: false, checkedAt: Date.now()});
        hide(button);
      })
      .finally(() => button.removeAttribute('disabled'));
  }

  // "Manage account" for the server's own account page, next to the hidden
  // Nabu Casa button; shown only after the shim says the page is available.
  function portalButton(root, hass) {
    const original = root.querySelector(ACCOUNT_LINKS);
    const actions = original?.parentElement;
    if (!actions || typeof hass.callWS !== 'function') return;
    let button = actions.querySelector(`[${PORTAL}]`);
    if (!button) {
      if (recentlyRefused()) return;
      button = document.createElement('ha-button');
      button.setAttribute(PORTAL, '');
      button.setAttribute('appearance', 'filled');
      button.append(document.createTextNode(''));
      hide(button);
      button.addEventListener('click', () => openPortal(button));
      actions.insertBefore(button, original);
    }
    portalHass.set(button, hass);
    const label = localize(hass, `${K}manage_account`) || texts(hass).manage;
    const text = button.firstChild;
    if (text && text.nodeType === Node.TEXT_NODE && text.data !== label) text.data = label;
    if (portalState.available === true) hide(button, false);
    else portalAvailable(hass).then(ok => hide(button, !ok), () => hide(button));
  }
  const NABU_CASA_LINKS = 'ha-button[href*="nabucasa.com"], ha-icon-button[href*="nabucasa.com"]';

  function overview(host) {
    const root = host.shadowRoot;
    const hass = host.hass;
    if (!root || !hass) return;
    const t = texts(hass);
    // Manage account and the trial/canceled/expired alert buttons all go to the
    // Nabu Casa account portal; the self-hosted server has none.
    style(root, `${ACCOUNT_LINKS}{display:none!important}`);
    portalButton(root, hass);
    // The top card thanks you for funding the Open Home Foundation. Its text is
    // hidden only when it is that funding text; the card stays while it shows
    // an alert (for example expired).
    const summary = root.querySelector('ha-card.summary-card');
    const content = summary?.querySelector(':scope > .card-content');
    const known = [localize(hass, `${K}funding_note`), localize(hass, `${K}thank_you_note`)].filter(Boolean);
    const funding = Boolean(content) && known.length > 0 &&
      [...content.querySelectorAll('p')].some(el => known.includes(el.textContent.trim()));
    hide(content, funding);
    if (summary) hide(summary, funding && !summary.querySelector('ha-alert'));

    const header = root.querySelector('.account-header');
    const title = header?.querySelector('.card-title');
    if (title && title.textContent.trim() === localize(hass, `${K}nabu_casa_account`)) setText(title, t.account);
    const logo = header?.querySelector('img.nc-logo');
    if (logo && logo.alt !== t.logo) logo.alt = t.logo;

    // Subscription: the server has no subscription and no renewal date.
    const plan = host.subscription?.billing_plan_type;
    if ((!plan || plan === 'selfhost') && host.cloudStatus?.active_subscription === true) {
      const row = rowByHeadline(header?.closest('ha-card') || root, hass, `${K}subscription`);
      setText(row?.querySelector('[slot="supporting-text"]'), t.subscription);
    }

    replaceText(root, localize(hass, `${K}overview.features_intro`), t.featuresIntro);

    // "Alexa and Google": only Google is offered.
    const assistants = root.querySelector(`ha-list-item-button[href="${ASSISTANTS}"]`);
    if (assistants) {
      setText(assistants.querySelector('[slot="headline"]'), t.googleName);
      setText(assistants.querySelector('[slot="supporting-text"]'),
        host.cloudStatus?.google_registered ? t.googleOn : t.googleOff);
    }
  }

  function onboardingCard(host) {
    const root = host.shadowRoot;
    if (!root || !host.hass) return;
    replaceText(root, localize(host.hass, `${K}onboarding.ready_text`), texts(host.hass).ready);
  }

  function onboardingDialog(host) {
    const root = host.shadowRoot;
    const hass = host.hass;
    if (!root || !hass) return;
    const t = texts(hass);
    style(root, '');
    for (const icon of root.querySelectorAll('.option-icon.alexa')) hide(icon.closest('.option-card'));
    replaceText(root, localize(hass, `${K}onboarding.voice_helper`), t.voiceHelper);
    replaceText(root, localize(hass, `${K}onboarding.voice_body`), t.voiceBody);
    replaceText(root, localize(hass, `${C}account.onboarding.ha_cloud_sub`), t.voiceSub);
  }

  // Hide a card's action bar (its top border and padding) once every button in
  // it is a hidden nabucasa.com link, so no empty strip stays behind.
  function hideEmptyActions(root) {
    for (const actions of root.querySelectorAll('.card-actions')) {
      const items = [...actions.children].filter(item => item.localName !== 'style');
      hide(actions, items.length > 0 && items.every(item => item.matches(NABU_CASA_LINKS)));
    }
  }

  function remote(host) {
    const root = host.shadowRoot;
    const hass = host.hass;
    if (!root || !hass) return;
    style(root, `${NABU_CASA_LINKS}{display:none!important}`);
    hideEmptyActions(root);
    // Reactivation "via your Nabu Casa account" has nothing behind it here.
    hide(rowByHeadline(root, hass, `${K}remote.external_activation`));
    // Custom domains are not offered.
    for (const tip of root.querySelectorAll('ha-tip')) {
      if (tip.querySelector('a[href*="nabucasa.com"]')) hide(tip);
    }
    replaceText(root, localize(hass, `${K}remote.info_instance_will_be_available`), texts(hass).address);
  }

  function backup(host) {
    const root = host.shadowRoot;
    const hass = host.hass;
    if (!root || !hass) return;
    style(root, `${NABU_CASA_LINKS}{display:none!important}`);
    hideEmptyActions(root);
    const t = texts(hass);
    replaceText(root, localize(hass, `${K}backup.cloud_info`), t.backupInfo);
    replaceText(root, localize(hass, `${K}backup.cloud_info_no_access`), t.noAccess);
  }

  function assistantsPage(host) {
    if (!host.shadowRoot) return;
    // Alexa is not offered (the shim also keeps it switched off).
    style(host.shadowRoot, 'cloud-alexa-pref{display:none!important}');
  }

  function googlePref(host) {
    const root = host.shadowRoot;
    const hass = host.hass;
    if (!root || !hass) return;
    // Nabu Casa's guide describes their service, not the owner's own Google project.
    style(root, `${NABU_CASA_LINKS}{display:none!important}`);
    replaceText(root, localize(hass, `${K}google.not_configured_text`), texts(hass).google);
    for (const link of root.querySelectorAll('ha-alert li a[href*="nabucasa.com/config/google_assistant"]')) {
      if (!link.getAttribute('href').includes('#')) hide(link.closest('li'));
    }
  }

  // --- Signed out: accounts come from the server administrator (shim 1.10.0) ---
  const C = 'ui.panel.config.cloud.';
  const V = 'ui.panel.config.voice_assistants.assistants.cloud.';
  const LOGIN = '/config/cloud/login';
  const REGISTER = '/config/cloud/register';
  const INFO_COMMAND = 'selfhost/link_info';
  const FORGOT = 'data-selfhost-forgot';
  const infoState = {checking: null};
  const intercepted = new WeakSet();

  // Home Assistant's own navigate(): replace the address, then tell the app.
  function navigate(path) {
    history.replaceState(history.state, '', path);
    const event = new Event('location-changed', {bubbles: true, composed: true});
    event.detail = {replace: true};
    window.dispatchEvent(event);
  }

  function fire(host, type, detail) {
    const event = new Event(type, {bubbles: true, composed: true});
    event.detail = detail;
    host.dispatchEvent(event);
  }

  // Run instead of a button's own click handler (capture runs first; Lit's listener never sees it).
  function intercept(button, action) {
    if (!button || intercepted.has(button)) return;
    intercepted.add(button);
    button.addEventListener('click', event => {
      event.stopImmediatePropagation();
      event.preventDefault();
      action();
    }, true);
  }

  // The server's account reset page: asked once per page load (administrators only).
  function resetAddress(hass) {
    if (!infoState.checking) {
      infoState.checking = Promise.resolve()
        .then(() => hass.callWS({type: INFO_COMMAND}))
        .then(result => {
          // https, no user info or query: the whole address is origin + path + #forgot.
          const url = new URL(result?.reset_url);
          const plain = url.protocol === 'https:' && url.href === url.origin + url.pathname + '#forgot';
          return plain && url.pathname.endsWith('/portal/') ? url.href : '';
        })
        .catch(() => '');
    }
    return infoState.checking;
  }

  function buttonByText(root, selector, text) {
    if (!text) return null;
    return [...root.querySelectorAll(selector)].find(el => el.textContent.trim() === text) || null;
  }

  function cloudStart(host) {
    const root = host.shadowRoot;
    const hass = host.hass;
    if (!root || !hass) return;
    const t = texts(hass);
    style(root, `.footnote a[href*="nabucasa.com"]{display:none!important}`);
    replaceText(root, localize(hass, `${C}login.hero_title`), t.startTitle);
    replaceText(root, localize(hass, `${C}login.hero_lead`), t.startLead);
    replaceText(root, localize(hass, `${C}login.trial_note`), t.noAccount);
    replaceText(root, localize(hass, `${C}login.feature_voice_control_title`), t.googleTitle);
    replaceText(root, localize(hass, `${C}login.feature_voice_control_body`), t.googleBody);
    // Funding the Open Home Foundation through a subscription does not apply here.
    const support = localize(hass, `${C}login.feature_support_title`);
    for (const title of root.querySelectorAll('.feature-title')) {
      if (support && title.textContent.trim() === support) hide(title.closest('.feature'));
    }
    hide(buttonByText(root, '.action-buttons ha-button', localize(hass, `${C}register.headline`)));
    // "This service is run by our partner Nabu Casa": not this one.
    for (const note of root.querySelectorAll('p.footnote')) {
      if (note.querySelector('a[href*="nabucasa.com"]')) hide(note);
    }
  }

  // Core's sign-in form (Link page, voice wizard).
  function cloudLogin(host) {
    const root = host.shadowRoot;
    const hass = host.hass;
    if (!root || !hass) return;
    style(root, '');
    replaceText(root, localize(hass, `${C}login.sign_in_lead`), texts(hass).signInLead);
    const panel = host.translationKeyPanel || 'config.cloud';
    const original = buttonByText(root, `.card-actions ha-button:not([${FORGOT}])`,
      localize(hass, `ui.panel.${panel}.login.forgot_password`));
    const actions = original?.parentElement;
    if (!actions) return;
    // Core's own "forgot" button starts a mail reset in Home Assistant; open the server's page instead.
    hide(original);
    if (typeof hass.callWS !== 'function' || actions.querySelector(`[${FORGOT}]`)) return;
    resetAddress(hass).then(address => {
      if (!address || actions.querySelector(`[${FORGOT}]`) || !original.isConnected) return;
      const link = document.createElement('ha-button');
      link.setAttribute(FORGOT, '');
      link.setAttribute('appearance', 'plain');
      link.setAttribute('href', `${address}&${pageHints(hass)}`);
      link.setAttribute('target', '_blank');
      link.setAttribute('rel', 'noopener noreferrer');
      link.textContent = original.textContent.trim();
      actions.insertBefore(link, original);
    });
  }

  // "Start free trial" links elsewhere (network URL card, backup settings, voice assistants).
  // One style element per shadow root: a caller's extra CSS goes in the same call.
  function registerLinks(host, css = '') {
    const root = host.shadowRoot;
    const hass = host.hass;
    if (!root || !hass) return;
    for (const button of root.querySelectorAll(`ha-button[href="${REGISTER}"]`)) {
      if (button.parentElement?.querySelector(`ha-button[href="${LOGIN}"]`)) {
        hide(button);
        continue;
      }
      button.setAttribute('href', LOGIN);
      setText(button.querySelector('span') || button, localize(hass, `${V}sign_in`));
    }
    style(root, `ha-button[href*="nabucasa.com"]{display:none!important}${css}`);
    replaceText(root, localize(hass, `${V}features.assistants.title`), texts(hass).googleName);
    replaceText(root, localize(hass, `${V}features.assistants.text`), texts(hass).assistantsBody);
    replaceText(root, localize(hass, `${V}features.remote_access.text`), texts(hass).remoteBody);
    for (const icon of root.querySelectorAll('voice-assistant-brand-icon')) {
      if (icon.voiceAssistantId === 'cloud.alexa') hide(icon);
    }
  }

  function registerPage() {
    if (location.pathname === REGISTER) navigate(LOGIN);
  }

  // Voice satellite wizard: its sign-up step becomes sign in.
  function wizardIntro(host) {
    registerLinks(host, 'img.nabu-casa-logo{display:none!important}');
    const root = host.shadowRoot;
    const hass = host.hass;
    if (!root || !hass) return;
    const signUp = buttonByText(root, '.footer ha-button', localize(hass, `${C}register.headline`));
    const label = localize(hass, `${C}login.sign_in`);
    if (!signUp || !label) return;
    setText(signUp, label);
    intercept(signUp, () => fire(host, 'cloud-step', {step: 'SIGNIN'}));
  }

  function wizardSignUp(host) {
    if (intercepted.has(host)) return;
    intercepted.add(host);
    fire(host, 'cloud-step', {step: 'SIGNIN'});
  }

  function wizardSignIn(host) {
    if (host.shadowRoot) style(host.shadowRoot, 'img.nabu-casa-logo{display:none!important}');
  }

  // --- Link sub-pages: no nabucasa.com help links, no "subscription" ---
  function helpLinks(host) {
    const root = host.shadowRoot;
    if (!root || !host.hass) return null;
    style(root, `${NABU_CASA_LINKS}{display:none!important}`);
    hideEmptyActions(root);
    return root;
  }

  function webhooks(host) {
    const root = helpLinks(host);
    if (root) replaceText(root, localize(host.hass, `${C}account.webhooks.companion_info`), texts(host.hass).cloudhooks);
  }

  function companion(host) {
    const root = helpLinks(host);
    if (root) replaceText(root, localize(host.hass, `${C}account.companion.webhook_info_one`), texts(host.hass).cloudhook);
  }

  function voicePrefs(host) {
    const root = helpLinks(host);
    if (root) replaceText(root, localize(host.hass, `${C}account.stt.description`), texts(host.hass).sttInfo);
  }

  function alreadyConnected(host) {
    const root = host.shadowRoot;
    const hass = host.hass;
    if (!root || !hass) return;
    style(root, '');
    const t = texts(hass);
    replaceText(root, localize(hass, `${C}dialog_already_connected.description`), t.otherHome);
    replaceText(root, localize(hass, `${C}dialog_already_connected.info_backups.description`), t.otherBackup);
    // The server reports no address of the other Home Assistant ("self-hosted").
    const address = host._params?.details?.remote_ip_address;
    if (typeof address === 'string' && !/[0-9a-f][.:][0-9a-f]/i.test(address)) {
      hide(root.querySelector('.instance-detail .obfuscated')?.closest('.instance-detail'));
    }
  }

  // Settings dashboard: the Link row's "Google Home and Alexa".
  function dashboardList(host) {
    // The list has no hass of its own; its owner (ha-config-navigation) has.
    const hass = host.hass || host.getRootNode()?.host?.hass;
    const root = host.shadowRoot;
    if (!root || !hass) return;
    const wanted = localize(hass, `${C}description_features`);
    if (!wanted) return;
    for (const item of root.querySelectorAll('ha-list-item-button')) {
      if (item.href === '/config/cloud' && String(item.supportingText || '').trim() === wanted) {
        item.supportingText = texts(hass).features;
      }
    }
  }

  // The language lines changes.py writes under each "## version" heading.
  const NOTES = {en: '**English**', ko: '**한국어**', ja: '**日本語**'};

  // The app's changelog in one language; any other text comes back as it is.
  function oneLanguage(text, language) {
    if (typeof text !== 'string') return text;
    const lines = text.split('\n');
    const label = line => Object.keys(NOTES).find(code => NOTES[code] === line.trim());
    const found = new Set(lines.map(label));
    if (!Object.keys(NOTES).every(code => found.has(code))) return text;
    let keep = true;
    return lines.filter(line => {
      const code = label(line);
      if (code) keep = code === language;
      else if (/^#+ /.test(line)) keep = true;
      return keep && !code;
    }).join('\n');
  }

  // Before ha-markdown renders, so all languages never show even for a moment.
  function releaseNotes() {
    customElements.whenDefined('ha-markdown').then(() => {
      const component = customElements.get('ha-markdown');
      if (!component || Object.prototype.hasOwnProperty.call(component.prototype, INSTALLED)) return;
      const original = component.prototype.willUpdate;
      component.prototype.willUpdate = function willUpdate(changed) {
        try {
          const hass = document.querySelector('home-assistant')?.hass;
          const language = String(hass?.language || 'en').split('-')[0];
          const text = oneLanguage(this.content, NOTES[language] ? language : 'en');
          if (text !== this.content) this.content = text;
        } catch (err) {
          // Fail open: the whole text stays.
        }
        return original?.call(this, changed);
      };
      Object.defineProperty(component.prototype, INSTALLED, {value: true});
      existing('ha-markdown', element => element.requestUpdate?.());
    }).catch(() => {});
  }

  function inScope() {
    return location.pathname.startsWith('/config');
  }

  // Bounded one-time pass for instances rendered before this module loaded.
  function existing(name, update) {
    const roots = [document];
    const seen = new Set();
    let budget = 10000;
    while (roots.length && budget > 0) {
      const root = roots.pop();
      if (seen.has(root)) continue;
      seen.add(root);
      for (const element of root.querySelectorAll('*')) {
        if (--budget < 0) return;
        if (element.localName === name) update(element);
        if (element.shadowRoot) roots.push(element.shadowRoot);
      }
    }
  }

  // anywhere: the voice wizard's Link steps also open outside Settings (never during onboarding).
  function adapt(name, change, anywhere = false) {
    const update = element => {
      try {
        if (anywhere ? !location.pathname.startsWith('/onboarding') : inScope()) change(element);
      } catch (err) {
        // Fail open: Home Assistant's own screen stays as it is.
      }
    };
    customElements.whenDefined(name).then(() => {
      const component = customElements.get(name);
      if (!component || Object.prototype.hasOwnProperty.call(component.prototype, INSTALLED)) return;
      const original = component.prototype.updated;
      component.prototype.updated = function updated(changed) {
        const result = original?.call(this, changed);
        update(this);
        return result;
      };
      Object.defineProperty(component.prototype, INSTALLED, {value: true});
      existing(name, update);
    }).catch(() => {});
  }

  try {
    adapt('cloud-account-overview', overview);
    adapt('cloud-account-onboarding', onboardingCard);
    adapt('dialog-cloud-onboarding', onboardingDialog);
    adapt('cloud-remote-pref', remote);
    adapt('cloud-backup-pref', backup);
    adapt('ha-config-voice-assistants-assistants', assistantsPage);
    adapt('cloud-google-pref', googlePref);
    adapt('cloud-start', cloudStart);
    adapt('cloud-register', registerPage);
    adapt('cloud-login', cloudLogin, true);
    adapt('cloud-step-intro', wizardIntro, true);
    adapt('cloud-step-signup', wizardSignUp, true);
    adapt('cloud-step-signin', wizardSignIn, true);
    adapt('cloud-discover', registerLinks);
    adapt('ha-config-url-form', registerLinks);
    adapt('ha-config-backup-settings', registerLinks);
    adapt('cloud-webhooks', webhooks);
    adapt('cloud-companion-pref', companion);
    adapt('cloud-ice-servers-pref', helpLinks);
    adapt('cloud-tts-pref', voicePrefs);
    adapt('dialog-cloud-already-connected', alreadyConnected);
    adapt('ha-config-navigation-list', dashboardList);
    releaseNotes();
  } catch (err) {
    // Fail open.
  }
})();
