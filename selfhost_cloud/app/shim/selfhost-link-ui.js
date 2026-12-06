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
//
// Rules: never throw into Home Assistant, never evaluate code, no network use
// except the one Home Assistant websocket command selfhost/portal_link (through
// hass.callWS, only when "Manage account" is shown or pressed), change nothing
// when an expected element or text is missing
// (fail open), and only run on the Link components listed at the bottom: each
// hook runs right after that component renders, so there is no page-wide
// observer and no polling.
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
      account: 'Self-hosted Link account',
      logo: 'Self-hosted Link',
      subscription: 'Self-hosted, no subscription needed',
      ready: 'Your Self-hosted Link server provides these features. Set them up now, or come back any time.',
      featuresIntro: 'Reach your home from anywhere, use voice, store a backup and more, through your own Self-hosted Link server.',
      backupInfo: 'You can store an encrypted Home Assistant backup on your Self-hosted Link server.',
      address: 'Your instance will be available at your Self-hosted Link address.',
      noAccess: 'Your Link server stores only the encrypted backup. Keep your encryption key safe.',
      google: 'To start using {google}, open the Google Home app, tap Add, then Works with Google Home, ' +
        'choose the service your Link server administrator set up (its name may start with "[test]"), and sign in ' +
        'with your Self-hosted Link account.',
      googleOn: '{google} linked',
      googleOff: 'Control your home with {google}',
      voiceHelper: 'Google and Home Assistant voice',
      voiceBody: 'Talk to your home your way with Assist, and you can add {google}.',
      manage: 'Manage account',
      openLink: 'Open your Link account page (this link works once, for 60 seconds)',
    },
    ko: {
      account: 'Self-hosted Link 계정',
      logo: 'Self-hosted Link',
      subscription: '셀프 호스팅, 구독 필요 없음',
      ready: 'Self-hosted Link 서버가 이 기능들을 제공합니다. 지금 설정하거나 언제든 나중에 다시 오세요.',
      featuresIntro: '직접 운영하는 Self-hosted Link 서버로 어디서든 집에 접속하고, 음성을 쓰고, 백업을 보관할 수 있습니다.',
      backupInfo: '암호화된 Home Assistant 백업을 Self-hosted Link 서버에 보관할 수 있습니다.',
      address: 'Self-hosted Link 주소로 접속할 수 있게 됩니다.',
      noAccess: 'Link 서버에는 암호화된 백업만 저장됩니다. 암호화 키를 안전하게 보관하세요.',
      google: '{google}{eul} 쓰려면 Google Home 앱에서 추가 → Google Home과 호환을 누르고, Link 서버 관리자가 ' +
        '만든 서비스(이름 앞에 "[test]"가 붙을 수 있음)를 골라 Self-hosted Link 계정으로 로그인하세요.',
      googleOn: '{google} 연결됨',
      googleOff: '{google}{ro} 집 제어',
      voiceHelper: 'Google 및 Home Assistant 음성',
      voiceBody: 'Assist로 원하는 방식으로 집과 대화하고, {google}도 추가할 수 있습니다.',
      manage: '계정 관리',
      openLink: 'Link 계정 페이지 열기(이 링크는 60초 동안 한 번만 쓸 수 있음)',
    },
    ja: {
      account: 'Self-hosted Link アカウント',
      logo: 'Self-hosted Link',
      subscription: 'セルフホスト(サブスクリプション不要)',
      ready: 'Self-hosted Link サーバーがこれらの機能を提供します。今すぐ設定するか、いつでも後から設定できます。',
      featuresIntro: '自分の Self-hosted Link サーバーで、どこからでも家にアクセスし、音声を使い、バックアップを保管できます。',
      backupInfo: '暗号化された Home Assistant のバックアップを Self-hosted Link サーバーに保管できます。',
      address: 'Self-hosted Link のアドレスで利用できるようになります。',
      noAccess: 'Link サーバーには暗号化されたバックアップだけが保存されます。暗号化キーは安全に保管してください。',
      google: '{google} を使うには、Google Home アプリで「追加」→「Google Home と連携」を開き、Link サーバーの' +
        '管理者が用意したサービス(名前の先頭に「[test]」が付くことがあります)を選んで、Self-hosted Link アカウントでログインしてください。',
      googleOn: '{google} 連携済み',
      googleOff: '{google} で家を操作',
      voiceHelper: 'Google と Home Assistant の音声',
      voiceBody: 'Assist で好きな方法で家と話せます。{google} も追加できます。',
      manage: 'アカウント管理',
      openLink: 'Link アカウントページを開く(このリンクは 60 秒間、一度だけ使えます)',
    },
  };

  function texts(hass) {
    const language = String(hass?.language || hass?.locale?.language || 'en').split('-')[0];
    const table = TEXT[language] || TEXT.en;
    // Name the Google service the way this Home Assistant's own Google card
    // does ("Google Assistant" before 2026.12, "Google Home" from 2026.12).
    const google = localize(hass, `${K}google.title`) || 'Google Home';
    const result = {googleName: google};
    const fill = {google, ...koreanParticles(google)};
    for (const [name, value] of Object.entries(table)) {
      result[name] = value.replace(/\{(google|eul|ro)\}/g, (match, key) => fill[key]);
    }
    return result;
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
    link.style.cssText = 'align-self:center;padding:0 8px';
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
        const address = portalAddress(result?.url);
        if (!address) throw new Error('no address');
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

  function adapt(name, change) {
    const update = element => {
      try {
        if (inScope()) change(element);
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
  } catch (err) {
    // Fail open.
  }
})();
