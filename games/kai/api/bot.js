// KAI Telegram bot: opens the Mini App. Webhook + one-time setup (GET /api/bot?setup=1).
// The token lives only in the Vercel env KAI_BOT_TOKEN; Telegram must send our secret header.
import crypto from 'node:crypto';

const TOKEN = (process.env.KAI_BOT_TOKEN || '').trim().replace(/^['"]|['"]$/g, '').replace(/^bot/, '');
const APP = 'https://kai-24-worlds.vercel.app';
const SECRET = crypto.createHash('sha256').update('kai-webhook:' + TOKEN).digest('hex').slice(0, 40);
const MISSIONS = ['c1m1', 'c1m2', 'c1m3', 'c2m1', 'c2m2', 'c2m3', 'c3m1', 'c3m2', 'c3m3'];

const TX = {
  ru: {
    hi: (n) => `Привет${n ? ', ' + n : ''}! Я Кай. 🕶️\n\nNeon Bay, 1986. Синдикат «Чёрный сигнал» захватил телебашню и управляет дронами над городом.\n\nАкт I: 3 главы, 9 миссий — ночная погоня, осада крыши и бегство по эстакаде.`,
    play: '🎮 Играть', ch: ['🏎️ Глава 1', '🎯 Глава 2', '🏃 Глава 3'],
    help: 'Нажми «Играть», чтобы открыть игру. /missions — выбрать главу.',
    missions: 'Выбери главу:',
    cmd: [['start', 'Открыть игру'], ['missions', 'Главы и миссии'], ['help', 'Как играть']],
    short: "Кай и Neon Bay '86: 3D-кампания с гонками, перестрелками и забегами прямо в Telegram.",
    desc: "Neon Bay, 1986. Кай против синдиката «Чёрный сигнал». 3D-миссии с сюжетом: ночные погони, бои с дронами, побег по неоновой эстакаде. Играй прямо в Telegram.",
    menu: 'Играть',
  },
  uz: {
    hi: (n) => `Salom${n ? ', ' + n : ''}! Men Kayman. 🕶️\n\nNeon Bay, 1986. «Qora signal» sindikati teleminorani egallab, shahar ustidagi dronlarni boshqarmoqda.\n\nI akt: 3 bob, 9 topshiriq — tungi quvlash, tom qamali va estakadada qochish.`,
    play: "🎮 O'ynash", ch: ['🏎️ 1-bob', '🎯 2-bob', '🏃 3-bob'],
    help: "O'yinni ochish uchun «O'ynash»ni bosing. /missions — bobni tanlash.",
    missions: 'Bobni tanlang:',
    cmd: [['start', "O'yinni ochish"], ['missions', 'Boblar va topshiriqlar'], ['help', "Qanday o'ynash"]],
    short: "Kay va Neon Bay '86: Telegram ichida poyga, otishma va yugurishli 3D kampaniya.",
    desc: "Neon Bay, 1986. Kay «Qora signal» sindikatiga qarshi. Syujetli 3D topshiriqlar: tungi quvlashlar, dronlar bilan jang, neon estakadada qochish. Telegram ichida o'ynang.",
    menu: "O'ynash",
  },
  en: {
    hi: (n) => `Hi${n ? ', ' + n : ''}! I'm Kai. 🕶️\n\nNeon Bay, 1986. The Black Signal syndicate seized the TV tower and runs the drones over the city.\n\nAct I: 3 chapters, 9 missions — a night chase, a rooftop siege and a causeway escape.`,
    play: '🎮 Play', ch: ['🏎️ Chapter 1', '🎯 Chapter 2', '🏃 Chapter 3'],
    help: 'Tap Play to open the game. /missions to pick a chapter.',
    missions: 'Pick a chapter:',
    cmd: [['start', 'Open the game'], ['missions', 'Chapters and missions'], ['help', 'How to play']],
    short: "Kai and Neon Bay '86: a 3D story campaign with racing, shootouts and runs, right in Telegram.",
    desc: 'Neon Bay, 1986. Kai versus the Black Signal syndicate. Story-driven 3D missions: night chases, drone fights, an escape down a neon causeway. Play right in Telegram.',
    menu: 'Play',
  },
};
const lang = (c) => (c || '').startsWith('uz') ? 'uz' : ['ru', 'kk', 'ky', 'tg', 'be', 'uk'].some(p => (c || '').startsWith(p)) ? 'ru' : 'en';

async function tg(method, body) {
  const r = await fetch(`https://api.telegram.org/bot${TOKEN}/${method}`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body || {}) });
  return r.json().catch(() => ({ ok: false }));
}
const app = (q = '') => ({ web_app: { url: APP + '/' + q } });

async function setup() {
  const out = {};
  out.webhook = (await tg('setWebhook', { url: APP + '/api/bot', secret_token: SECRET, allowed_updates: ['message', 'callback_query'], drop_pending_updates: true })).ok;
  for (const l of ['ru', 'uz', 'en']) {
    const t = TX[l], lc = l === 'en' ? undefined : l;
    await tg('setMyCommands', { commands: t.cmd.map(([command, description]) => ({ command, description })), ...(lc ? { language_code: lc } : {}) });
    await tg('setMyShortDescription', { short_description: t.short, ...(lc ? { language_code: lc } : {}) });
    await tg('setMyDescription', { description: t.desc, ...(lc ? { language_code: lc } : {}) });
  }
  out.menu = (await tg('setChatMenuButton', { menu_button: { type: 'web_app', text: TX.en.menu, web_app: { url: APP + '/' } } })).ok;
  const me = await tg('getMe'); out.username = me.result?.username; out.ok = !!me.ok;
  if (!me.ok) { out.error = me.description || 'no answer'; out.shape = /^\d{6,12}:[\w-]{30,}$/.test(TOKEN) ? 'looks like a token' : `unexpected format (length ${TOKEN.length})`; }
  return out;
}

export default async function handler(req, res) {
  if (!TOKEN) return res.status(500).json({ ok: false, error: 'KAI_BOT_TOKEN missing' });
  if (req.method === 'GET') {
    if (req.query?.setup) return res.status(200).json(await setup());
    return res.status(200).json({ ok: true });
  }
  if (req.headers['x-telegram-bot-api-secret-token'] !== SECRET) return res.status(401).end();
  const u = req.body || {};
  try {
    const m = u.message;
    if (m?.text && m.chat?.type === 'private') {
      const l = lang(m.from?.language_code), t = TX[l];
      const [cmd, arg] = m.text.trim().split(/\s+/, 2);
      if (cmd === '/start') {
        const q = MISSIONS.includes(arg) ? `?mission=${arg}` : '';
        await tg('sendMessage', { chat_id: m.chat.id, text: t.hi((m.from?.first_name || '').slice(0, 32)),
          reply_markup: { inline_keyboard: [[{ text: t.play, ...app(q) }], t.ch.map((c, i) => ({ text: c, ...app(`?chapter=c${i + 1}`) }))] } });
      } else if (cmd === '/missions') {
        await tg('sendMessage', { chat_id: m.chat.id, text: t.missions, reply_markup: { inline_keyboard: t.ch.map((c, i) => [{ text: c, ...app(`?chapter=c${i + 1}`) }]) } });
      } else {
        await tg('sendMessage', { chat_id: m.chat.id, text: t.help, reply_markup: { inline_keyboard: [[{ text: t.play, ...app() }]] } });
      }
    }
  } catch (e) { console.log('[kai-bot]', String(e).slice(0, 200)); }
  return res.status(200).json({ ok: true });
}
