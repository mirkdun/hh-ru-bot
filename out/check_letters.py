"""Проверить чаты откликов за 24ч: есть ли кнопка 'Добавить сопроводительное'."""
import sys, json, time
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession

CHATS = [
 (5807310462,139652272),(5807336832,139466113),(5807403849,139646024),(5807529543,139575038),
 (5807544818,138603919),(5807545194,129947738),(5807598563,135721205),(5807598828,138972461),
 (5807599145,138962594),(5807599497,139572429),(5807600045,139673001),(5807602296,139485324),
 (5807602728,139531174),(5807603337,139544165),(5807607794,138879304),(5807608095,131665795),
 (5807608383,139549256),(5807610740,138721365),(5807614150,138704092),
]
s = HhSession(); page = s.page
res = {}
for cid, vid in CHATS:
    try:
        page.goto(f"https://hh.ru/chat/{cid}", wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(5000)
        try:
            b = page.query_selector('button[data-qa="cookies-policy-informer-accept"]')
            if b: b.click(timeout=1500); page.wait_for_timeout(400)
        except Exception: pass
        info = page.evaluate(r"""() => {
          const btns = [...document.querySelectorAll('button[data-qa="chatik-chat-message-applicant-action"]')];
          // заголовок чата
          let title='';
          const h = document.querySelector('[data-qa="chat-title"], [class*="chat-title"], [class*="ChatHeader"]');
          if (h) title = (h.innerText||'').trim();
          if (!title) {
            // fallback: ищем название вакансии в первом системном сообщении
            const sys = [...document.querySelectorAll('[data-qa*="chatik-chat-message"]')].map(e=>(e.innerText||''));
            const m = sys.join(' ').match(/Отклик на вакансию[:\s]*([\s\S]{0,120})/);
            if (m) title = m[1].slice(0,100);
          }
          return {nBtn: btns.length, title: title.slice(0,150)};
        }""")
        res[str(cid)] = {"vacancyId": vid, **info}
        print(cid, vid, "BTN", info["nBtn"], "|", info["title"].replace("\n"," ")[:90], flush=True)
    except Exception as e:
        res[str(cid)] = {"vacancyId": vid, "error": str(e)[:150]}
        print(cid, vid, "ERROR", str(e)[:100], flush=True)
    time.sleep(2)
json.dump(res, open("/home/ubuntu/hh_bot/out/letter_check.json","w"), ensure_ascii=False, indent=1)
s.close()
print("DONE")
