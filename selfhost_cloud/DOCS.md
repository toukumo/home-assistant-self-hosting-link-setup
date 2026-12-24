# Self-hosted Link

Connects Home Assistant's built-in Link (called Home Assistant Cloud before Home Assistant 2026.12) to your own Link server and keeps it working after Home Assistant updates.

## Setup

1. Start this app and open it from the sidebar.
2. Choose `ha-connection.json` from your server administrator and press **Connect**. Home Assistant restarts once.
3. Sign in under **Settings → Home Assistant Link** (called Home Assistant Cloud before 2026.12) with the account from your server administrator.

## What the app does

- Installs a small `custom_components/cloud` that only changes where Link signs in. Everything else is the built-in Link.
- Every five minutes it checks those files and the Link status, puts back anything missing and restarts Home Assistant at most once per update.
- If Home Assistant changes in a way the app does not know, Link stays stopped so your login is safe, and a notification says what you can do.
- Before you install a Home Assistant update, the app reads that release's public Link files (GitHub and PyPI; nothing about your home is sent) and checks them against the same rules. If Link would stop, it presses **Skip** on that update for you and explains why; Home Assistant keeps running as it is. If a newer app version supports that release later, the update is offered again by itself. A skip you set yourself is never undone. To install a held update anyway: open **Settings → System → Updates** and choose **Show skipped updates**.
  Keep automatic updates for Home Assistant Core off; otherwise the app can only warn.
  Home Assistant itself looks for new Core and OS versions once a day; the app asks it to look every hour, so a new release is checked within about an hour.
- If Link is down and only a newer version of this app can fix it, the app installs that version as soon as Home Assistant offers it, instead of waiting the day Home Assistant normally waits before an automatic app update. While Link works, new app versions arrive through the normal automatic update.
- A change that only touches one feature (for example account sign-up, or your own voice services) turns off just that feature, keeps the rest of Link running, and says so in a notification.
- If Link stops after a Home Assistant update and worked on an earlier version, the app page shows **Go back to <version>**. It installs that earlier Home Assistant (a backup is made first) and holds back the newer one. It never goes back to 2026.11.2, and it only acts when you press the button.
- The app page and its notifications use the name Home Assistant uses: Cloud (Self-hosted Cloud, **Settings → Home Assistant Cloud**) before Home Assistant 2026.12, Link from 2026.12 on. The app's own name (**Settings → Apps → Self-hosted Link**) stays. The app page and the Link account page follow Home Assistant's light or dark theme.

## What the Link screens show

Home Assistant's own Link screens stay as they are, with Self-hosted Link wording: the account card says **Self-hosted Link account** and **Self-hosted, no subscription needed**; Nabu Casa account buttons, the subscription thank-you text, external activation, the custom domain tip and Amazon Alexa (not offered) are hidden, and **Manage account** opens your Link server's own account page (below). Remote access notifications say Self-hosted Link. If Home Assistant changes these screens, they simply show Home Assistant's original text (the subscription line then says "Unknown"); Link keeps working.

**Signed out (app 1.15.0):** the Link start page and sign-in form speak of your **Self-hosted Link account**. There is no free trial or sign-up: accounts are created by your Link server administrator, so **Start free trial** buttons are hidden or lead to sign in, and Home Assistant answers a sign-up attempt with "Accounts are created by your Self-hosted Link server administrator" (nothing is signed out). **Forgot password?** opens your Link server's own reset page. The webhooks, companion app, WebRTC and voice pages drop the Nabu Casa help links and subscription sentences. Link speech uses your home's own voice services for any language and Azure voice name (for example **AmberNeural** or **JennyNeural**): the service speaks with its default voice, Japanese with the Japanese service when one is set. The "New speech-to-text engine" preview in Home Assistant Labs has no effect here; speech-to-text keeps using your own services. System health no longer shows the "Reach authentication server" check, which tested an Amazon address the self-hosted server never uses.

로그아웃 상태(앱 1.15.0): Link 시작 화면과 로그인 화면이 **Self-hosted Link 계정**을 안내합니다. 무료 체험이나 가입은 없습니다. 계정은 Link 서버 관리자가 만들기 때문에 **무료 체험 시작** 버튼은 숨겨지거나 로그인으로 이어지고, 가입을 시도하면 Home Assistant가 "계정은 Self-hosted Link 서버 관리자가 만듭니다."라고 알립니다(로그아웃되지 않음). **비밀번호가 기억나지 않으세요?**를 누르면 Link 서버의 재설정 페이지가 열립니다. Link 음성은 언어나 Azure 음성 이름(예: **AmberNeural**, **JennyNeural**)과 관계없이 집의 음성 서비스를 쓰고, 그 서비스의 기본 음성으로 말합니다(일본어는 일본어 서비스가 있으면 그쪽). Home Assistant 실험실의 "새로운 음성 인식 엔진" 미리 보기는 여기서 효과가 없고, 음성 인식은 계속 집의 서비스를 씁니다. 시스템 상태에서는 자체 서버가 쓰지 않는 Amazon 주소를 확인하던 "인증 서버 연결" 항목이 빠집니다.

**Google Home:** in the Google Home app tap **Add → Works with Google Home**, choose the service your Link server administrator set up (its name may start with "[test]"), and sign in with your Self-hosted Link account. Then turn on Google Home (called Google Assistant on older Home Assistant) under **Settings → Voice assistants**.

Link 화면에는 Self-hosted Link 문구가 보입니다(계정 카드, 구독 필요 없음). Nabu Casa 계정 버튼·후원 문구·외부 활성화·사용자 도메인 안내·Alexa(제공하지 않음)는 숨겨집니다. **Google Home 연결:** Google Home 앱에서 **추가 → Google Home과 호환**을 누르고 Link 서버 관리자가 만든 서비스(이름 앞에 "[test]"가 붙을 수 있음)를 골라 Self-hosted Link 계정으로 로그인한 뒤, **설정 → 음성 어시스턴트**에서 Google Home(이전 Home Assistant에서는 Google Assistant)을 켭니다.

## Link account page

Your Link server has a small account page of its own (no billing, plans or Alexa: there is nothing to pay). Open it with **Manage account** on the Link account card (**Settings → Home Assistant Link**), or with **Open Link account page** on this app's page; both sign you in for you (Home Assistant administrators only). You can also open `<your Link server address>/portal/` in any browser and sign in with your Link email and password; **Forgot password?** there sends the usual reset link.

- **Overview:** your account email, whether Home Assistant is connected now (or when it was last seen), the remote access address and whether it is connected, whether Google Home is linked, when Home Assistant last fetched the server recovery kit, whether 2-step verification is on, and **Open Home Assistant**.
- **Connected devices** (only on servers set up for it): every Home Assistant device that uses the server, with **Disconnect** and **Reconnect**. **Add a device** creates another account; download its **Connection file** and choose it in the Self-hosted Link app of that Home Assistant.
- **Backups:** the Link backups stored on the server, each with **Download**, for when Home Assistant itself is gone. They are encrypted; restoring one needs the backup encryption key from your Home Assistant emergency kit.
- **Change password:** Home Assistant stays signed in, unless you tick **Also sign out everywhere**.
- **Sign out everywhere:** ends every sign-in. Home Assistant must then sign in again under **Settings → Home Assistant Link**, and Google Home must be linked again in the Google Home app.
- **2-step verification (optional, off by default; app 1.14.0):** add one or more of an **authenticator app** (QR code, or the setup key for apps on a computer), an **email code** (only when the server can send mail) and **passkeys** (Windows Hello, a phone or a security key). Turning it on shows 10 single-use **recovery codes** once; keep them safe. Signing in then needs the password and a code (or a passkey alone on the account page). On Home Assistant's Link screen, after the password Home Assistant asks for a code: type the authenticator code, the emailed code, a recovery code, or (if you use passkeys) a **Home Assistant sign-in code** from the account page. Turning it on or changing it never signs Home Assistant out; it applies at the next sign-in. Adding or removing a method asks for the password and a current code (or a passkey) again. It can only be turned on while Home Assistant runs this app 1.14.0 or newer (Home Assistant reports this within an hour of connecting). A password reset by email still needs the second step afterwards; when email is one of your methods, the reset page also asks for an authenticator or recovery code. Linking Google Home asks for a code too (leave the code empty to get one by email). The TOTP key is derived from the server's account key, so keep the server's recovery kit private. Lost every method and every recovery code: the server owner can turn it off on the server (`docker exec <backend container> python /app/two_step_admin.py disable`).

Note for server administrators: where the server's API address uses the same hostname as the household's remote Home Assistant address (for example `https://host/ha-cloud` with Home Assistant at `https://host`), the account page shares a browser origin with Home Assistant. Running the API address on its own hostname keeps the two isolated.

Link 계정 페이지: Link 서버에는 작은 계정 페이지가 있습니다(결제·요금제·Alexa 없음). Link 계정 카드(**설정 → Home Assistant Link**)의 **계정 관리** 또는 이 앱 화면의 **Link 계정 페이지 열기**를 누르면 로그인된 상태로 열립니다(Home Assistant 관리자만). 브라우저에서 `<Link 서버 주소>/portal/`을 열어 Link 이메일·비밀번호로 로그인할 수도 있고, **비밀번호를 잊으셨나요?**로 재설정 링크를 받을 수 있습니다. 개요(연결 상태, 원격 주소, Google Home 연결, 복구 키트를 받은 때, 2단계 인증 상태), **연결된 기기**(이 기능을 설정한 서버에만 있음. 기기 추가, 연결 끊기, 다시 연결), 서버에 보관된 백업 다운로드(암호화돼 있어 복원에는 비상 키트의 백업 암호화 키가 필요), 비밀번호 변경(Home Assistant 로그인은 유지, **동시에 모든 곳에서 로그아웃**을 고르면 다시 로그인 필요), **모든 곳에서 로그아웃**(Home Assistant는 **설정 → Home Assistant Link**에서 다시 로그인, Google Home은 다시 연결)이 있습니다. **2단계 인증**(선택, 기본은 꺼짐, 앱 1.14.0): **인증 앱**(QR 코드, 또는 컴퓨터용 앱을 위한 설정 키), **이메일 코드**(서버가 메일을 보낼 수 있을 때만), **패스키**(Windows Hello, 휴대전화, 보안 키)를 하나 이상 등록합니다. 켤 때 한 번만 쓸 수 있는 **복구 코드** 10개가 한 번만 보이니 안전하게 보관하세요. 그 뒤 로그인에는 비밀번호와 코드가 필요합니다(계정 페이지는 패스키만으로도 됨). Home Assistant의 Link 화면에서는 비밀번호 다음에 코드를 묻습니다. 인증 앱 코드, 메일로 받은 코드, 복구 코드, 또는 패스키 사용자라면 계정 페이지에서 받은 **Home Assistant 로그인 코드**를 입력하세요. 켜거나 바꿔도 Home Assistant는 로그아웃되지 않고 다음 로그인부터 적용됩니다. 방법을 추가·삭제할 때는 비밀번호와 현재 코드(또는 패스키)를 다시 확인합니다. Home Assistant가 이 앱 1.14.0 이상을 쓸 때만 켤 수 있습니다(지원 여부는 연결 뒤 1시간 안에 확인됨). 메일로 비밀번호를 재설정해도 그 뒤 로그인에는 2단계 인증이 필요하고, 이메일을 2단계 인증 방법으로 쓰면 재설정 페이지에서 인증 앱 코드나 복구 코드도 묻습니다. Google Home 연결에도 코드가 필요합니다(코드 칸을 비워 두면 이메일로 받음). 모든 방법과 복구 코드를 잃었다면 서버 소유자가 서버에서 끌 수 있습니다(`docker exec <백엔드 컨테이너> python /app/two_step_admin.py disable`). 서버 관리자 참고: 서버 API 주소가 가정의 원격 Home Assistant 주소와 같은 호스트 이름을 쓰면(예: API `https://host/ha-cloud`, Home Assistant `https://host`) 계정 페이지와 Home Assistant가 같은 브라우저 출처(origin)를 공유합니다. API 주소를 별도 호스트 이름으로 두면 둘이 분리됩니다.

## Running it without a developer

The app is built so that nobody has to change code to keep Link working:

- **Home Assistant Core updates are optional.** The current version keeps working, so when in doubt, do not update. If you do, first open this app: its page shows whether the offered version was checked. Install only a version the app checked; it skips the ones that would stop Link. If the app could not check yet (no internet, or the app is stopped), wait.
- **Home Assistant OS and Supervisor updates** do not change Link and are safe to install.
- **Keep this app on automatic updates** and keep automatic updates for Home Assistant Core off.
- **Link stopped after an update:** press **Go back to <version>** on the app page. If that button is not there, Home Assistant keeps working without Link; restoring the backup made before the update (**Settings → System → Backups**) also brings Link back.
- **"Cannot reach the Link server":** check your home internet. If you run the server yourself, open your cloud provider's console (for Oracle Cloud: cloud.oracle.com → Compute → Instances) and press **Start** if the server is stopped.
- **The app page says the app is stopped:** press **Start** under **Settings → Apps → Self-hosted Link**. Link itself keeps running while the app is stopped, but do not install Home Assistant Core updates until the app runs again.
- **Once a year:** make sure your domain name is renewed (turn on auto-renew at the domain registrar).

## Server recovery kit (automatic)

Once Link is signed in, Home Assistant fetches your Link server's recovery kit about once a day and keeps the two newest copies, encrypted, in `/config/.selfhost-cloud/recovery/` (with its key next to them). Nothing needs doing: the kit is part of every Home Assistant backup. If the server is ever lost, it lets the server be rebuilt so this Home Assistant reconnects without pairing or signing in again; the steps for whoever rebuilds the server are in `deployment/recovery/RECOVERY.md` of the project repository. Treat Home Assistant backups as private: with the kit, someone could act as your Link server. The app page shows **Server recovery kit: up to date (date)**, or the last error. While the official Home Assistant Link is in use, no kit is fetched. If no fresh kit arrived for two weeks while Link is signed in, one quiet notification says so.

서버 복구 키트(자동): Link에 로그인하면 Home Assistant가 하루에 한 번쯤 Link 서버의 복구 키트를 받아 `/config/.selfhost-cloud/recovery/`에 암호화해 최신 2개를 보관합니다(키도 같은 폴더). 할 일은 없고, Home Assistant 백업에 함께 들어갑니다. 서버를 잃어도 이 키트로 서버를 다시 만들면 이 Home Assistant는 다시 연결하거나 로그인할 필요가 없습니다. 키트가 있으면 Link 서버 행세를 할 수 있으니 Home Assistant 백업은 비공개로 보관하세요. 앱 화면에 **서버 복구 키트: 최신(날짜)** 또는 마지막 오류가 보입니다. 공식 Link를 쓰는 동안에는 받지 않습니다.

## Voice

**Basic voice (app 1.16.0, on by default).** Link voice (speech-to-text and text-to-speech for Assist, the companion app and voice satellites) needs a voice engine. When this Home Assistant has no voice services of its own, the app sets one up by itself: it installs the official **Whisper** (speech-to-text) and **Piper** (text-to-speech) apps from Home Assistant's own app store, starts them, prepares the voices for the languages your assistants use, points Link voice at them and restarts Home Assistant once. If your default assistant has no speech-to-text, the Home Assistant Link assistant becomes the default; a default assistant that already has speech-to-text is never changed. The app page shows how far it is (**Basic voice: setting up…**, **on**, or what it waits for); a failed step is tried again later by itself.

- **Cost:** about 3.8 GB of disk for the two apps (setup waits until they fit with 2 GB to spare, about 6 GB free), about 0.5 GB of memory (it is not set up on machines with less than 2 GB), and a slow, simple voice: a short command takes several seconds on a Raspberry Pi 4, and Korean and Japanese recognition is weak. Piper downloads each language's voice (about 60 MB) the first time it speaks it.
- **Your own Whisper or Piper:** if you installed them yourself, they are used as they are (only started when stopped) and their options are never changed. For Japanese speech, turn on Piper's **Japanese** option.
- **Turn it off:** **Settings → Apps → Self-hosted Link → Configuration**, switch off **Basic voice** and save; it takes effect within a few minutes, without restarting the app. Link voice is then off (Home Assistant restarts once). Whisper and Piper stay installed; uninstall them under **Settings → Apps** if you no longer want them. If you stop or remove Whisper or Piper yourself, the app page says so and leaves them alone.
- Homes that use their own voice services are never changed. If you enter `tcp://core-whisper:10300` and `tcp://core-piper:10200` yourself under **Your own voice services**, they are your own services and the option leaves them alone. To install and start the two apps, this app now has Supervisor's "manager" permission, which lowers its security rating by one.

**Your own voice services (advanced).** Link speech can use your own Wyoming services instead. Under **Your own voice services** enter `tcp://IP:port` for STT and TTS (and optionally Japanese TTS) on your home network, press **Check** to see that each answers, then **Save voice services**. Home Assistant restarts once, and Basic voice is no longer used. Leave all fields empty and save to turn Link voice off; Basic voice then stays off until you switch its option off and on again.

기본 음성(앱 1.16.0, 기본으로 켜짐): 이 Home Assistant에 직접 운영하는 음성 서비스가 없으면 앱이 공식 **Whisper**(음성 인식)·**Piper**(음성 합성) 앱을 설치·시작하고, 어시스턴트가 쓰는 언어의 음성을 준비한 뒤 Link 음성이 그 앱을 쓰게 하고 Home Assistant를 한 번 재시작합니다. 기본 어시스턴트에 음성 인식이 없으면 Home Assistant Link 어시스턴트를 기본으로 정하고, 음성 인식이 있는 기본 어시스턴트는 바꾸지 않습니다. 디스크 약 3.8 GB(두 앱에 여유 2 GB를 더한 약 6 GB가 빌 때까지 기다림), 메모리 약 0.5 GB를 쓰고(메모리 2 GB 미만 기기에는 설정하지 않음), 느리고 단순한 음성입니다(Raspberry Pi 4에서 짧은 명령에 몇 초, 한국어·일본어 인식은 약함). 직접 설치한 Whisper·Piper는 옵션을 바꾸지 않고 그대로 씁니다(일본어 음성은 Piper의 **Japanese** 옵션을 켜세요). 끄려면 **설정 → 앱 → Self-hosted Link → 구성**에서 **기본 음성**을 끄고 저장하세요(앱 재시작 없이 몇 분 안에 적용). Link 음성이 꺼지고(재시작 1번) 두 앱은 설치된 채로 남습니다. 직접 멈추거나 지운 앱은 앱 화면에 알리기만 하고 건드리지 않습니다. **직접 운영하는 음성 서비스(고급)**에 집 네트워크의 Wyoming STT·TTS 주소(`tcp://IP:포트`)를 넣고 **확인** → **음성 서비스 저장**을 누르면 기본 음성 대신 그 서비스를 씁니다. 모두 비우고 저장하면 Link 음성이 꺼지고, 기본 음성은 옵션을 껐다 켤 때까지 꺼져 있습니다.

**Disconnect** restores your original `configuration.yaml`. It is available before you sign in to Link.

## Using the official Home Assistant Link for a while

**Use the official Home Assistant Link** switches this Home Assistant to Nabu Casa's official Link, for example to look at it or to use a Nabu Casa subscription. Home Assistant stops and starts once. Self-hosted Link is paused: remote access, Google and voice through your server are off until you come back. Your Self-hosted Link login, certificates and Link settings (`.cloud`, `.storage/cloud` and the `cloud:` block) are moved aside unchanged while Home Assistant is stopped, so signing in to Nabu Casa meanwhile cannot change them.
**Back to Self-hosted Link** puts everything back exactly as it was; whatever the official Link wrote meanwhile is kept aside in `.selfhost-cloud/`, never deleted. If the app or the board restarts in the middle of a switch, the app finishes or undoes it by itself and starts Home Assistant again.

공식 Home Assistant Link 잠시 쓰기: **공식 Home Assistant Link 사용**을 누르면 Home Assistant가 한 번 멈췄다 다시 시작하면서 Nabu Casa의 공식 Link로 바뀝니다. 그동안 Self-hosted Link는 멈추고(서버를 통한 원격 접속·Google·음성 꺼짐), 로그인·인증서·설정은 그대로 보관됩니다. **Self-hosted Link로 돌아가기**를 누르면 전환 전과 똑같이 돌아옵니다.

## Already using the older setup app?

If Link was installed by the older "Self-hosted Link setup" app (earlier name: Self-hosted Cloud setup), this app shows **Move to this app**.
It keeps your Link login and `configuration.yaml`, keeps the older copy aside, and restarts Home Assistant once.
If the older copy sends Link voice to your own speech services, those settings move too.
**Undo move** puts the older copy back.

예전 설치 앱으로 Link를 넣었다면 **이 앱으로 옮기기**가 보입니다. 로그인과 설정은 그대로이고, 직접 운영하는 음성 서비스 설정도 함께 옮겨집니다. **옮기기 되돌리기**로 원래대로 돌릴 수 있습니다.

## 한국어

1. 앱을 시작하고 사이드바에서 엽니다.
2. 서버 관리자에게 받은 `ha-connection.json`을 선택하고 **연결**을 누릅니다. Home Assistant가 한 번 재시작됩니다.
3. **설정 → Home Assistant Link**(2026.12 전에는 Home Assistant Cloud)에서 받은 계정으로 로그인합니다.

앱은 5분마다 상태를 확인하고, 업데이트 뒤 문제가 있으면 스스로 복구합니다. 알 수 없는 변경이면 로그인을 보호하려고 Link를 멈추고, 할 수 있는 조치를 알림으로 알려 줍니다.

Home Assistant 업데이트가 뜨면, 설치하기 전에 앱이 그 버전의 공개 Link 파일(GitHub·PyPI, 집 정보는 보내지 않음)을 같은 규칙으로 검사합니다. Link가 멈출 버전이면 그 업데이트를 대신 **건너뛰기**하고 이유를 알립니다. Home Assistant는 지금 버전으로 계속 동작합니다. 나중에 새 앱 버전이 그 버전을 지원하면 업데이트가 저절로 다시 표시됩니다. 직접 건너뛴 업데이트는 건드리지 않습니다. 그래도 설치하려면 **설정 → 시스템 → 업데이트**에서 **건너뛴 업데이트 표시**를 누르고 설치하세요. Home Assistant Core의 자동 업데이트는 꺼 두세요. 켜져 있으면 앱은 경고만 할 수 있습니다. Home Assistant는 새 Core·OS 버전을 하루에 한 번만 확인하지만, 앱이 1시간마다 확인을 요청하므로 새 버전은 약 1시간 안에 검사됩니다.

Link가 멈춰 있고 이 앱의 새 버전만 고칠 수 있는 상황이면, Home Assistant가 새 앱을 알려 주는 즉시 앱이 직접 설치합니다(평소의 자동 업데이트는 하루를 기다립니다). Link가 정상일 때는 평소대로 자동 업데이트로 받습니다.

기능 하나에만 영향을 주는 변경(예: 계정 가입, 직접 운영하는 음성 서비스)이면 그 기능만 끄고 나머지 Link는 계속 동작하며 알림으로 알려 줍니다.

Home Assistant 업데이트 뒤 Link가 멈췄고 이전 버전에서는 동작했다면, 앱 화면에 **<버전>(으)로 되돌리기**가 나타납니다. 누르면 먼저 백업한 뒤 이전 Home Assistant를 설치하고 새 버전은 보류합니다. 2026.11.2로는 절대 되돌리지 않고, 버튼을 눌렀을 때만 동작합니다.

앱 화면과 알림은 Home Assistant가 쓰는 이름을 따릅니다. 2026.12 이전 Home Assistant에서는 Cloud(Self-hosted Cloud, **설정 → Home Assistant Cloud**), 2026.12부터는 Link라고 씁니다. 앱 이름(**설정 → 앱 → Self-hosted Link**)은 그대로입니다. 앱 화면과 Link 계정 페이지는 Home Assistant의 밝은·어두운 테마를 따릅니다.

### 개발자 없이 운영하기

코드를 고치는 사람이 없어도 Link가 계속 동작하도록 만들어져 있습니다.

- **Home Assistant Core 업데이트는 안 해도 됩니다.** 지금 버전으로 계속 동작하니, 망설여지면 하지 마세요. 할 때는 먼저 이 앱을 열어 떠 있는 버전을 앱이 검사했는지 보고, 검사를 마친 버전만 설치하세요. Link를 멈추게 할 버전은 앱이 건너뜁니다. 앱이 아직 검사하지 못했으면(인터넷 문제, 앱 멈춤) 기다리세요.
- **Home Assistant OS·Supervisor 업데이트**는 Link를 바꾸지 않으므로 설치해도 됩니다.
- **이 앱의 자동 업데이트는 켜 두고**, Home Assistant Core의 자동 업데이트는 꺼 두세요.
- **업데이트 뒤 Link가 멈췄다는 알림:** 앱 화면의 **<버전>(으)로 되돌리기**를 누르세요. 그 버튼이 없어도 Home Assistant는 Link 없이 계속 동작합니다. 업데이트 전에 만들어진 백업을 복원해도(**설정 → 시스템 → 백업**) Link가 돌아옵니다.
- **"Link 서버에 연결되지 않음" 알림:** 집 인터넷을 확인하세요. 서버를 직접 운영한다면 클라우드 콘솔(Oracle Cloud: cloud.oracle.com → 컴퓨트 → 인스턴스)에서 서버가 중지돼 있으면 **시작**을 누르세요.
- **앱이 멈춰 있을 때:** **설정 → 앱 → Self-hosted Link**에서 **시작**을 누르세요. 앱이 멈춰 있어도 Link 자체는 계속 동작하지만, 앱이 다시 켜질 때까지 Home Assistant Core 업데이트는 하지 마세요.
- **1년에 한 번:** 도메인 이름이 갱신됐는지 확인하세요(도메인 등록 업체에서 자동 갱신을 켜 두세요).
