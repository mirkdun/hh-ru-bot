"""ГНИВЦ: native setter + input event для React state."""
import sys, json, time
sys.path.insert(0, "/home/ubuntu/hh_bot")
from bot.session import HhSession
CID = "5807603337"; VID = "139544165"
letter = json.load(open("/home/ubuntu/hh_bot/out/letters_24h.json"))[VID]
s = HhSession(); page = s.page
page.goto(f"https://hh.ru/chat/{CID}", wait_until="domcontentloaded", timeout=30000)
page.wait_for_timeout(7000)
try:
    b = page.query_selector('button[data-qa="cookies-policy-informer-accept"]')
    if b: b.click(timeout=2000); page.wait_for_timeout(400)
except Exception: pass
btn = page.query_selector('button[data-qa="chatik-chat-message-applicant-action"]')
btn.click(); page.wait_for_timeout(4500)
ta = page.query_selector('textarea[data-qa="text-input"]')
ta.click(); page.wait_for_timeout(400)
page.evaluate("""([sel,val])=>{
  const ta=document.querySelector(sel);
  const setter=Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype,'value').set;
  setter.call(ta,val);
  ta.dispatchEvent(new Event('input',{bubbles:true}));
  ta.dispatchEvent(new Event('change',{bubbles:true}));
  ta.dispatchEvent(new InputEvent('beforeinput',{bubbles:true}));
}""", ["textarea[data-qa='text-input']", letter])
page.wait_for_timeout(1500)
state = page.evaluate("""() => {
  const ta=document.querySelector('textarea[data-qa="text-input"]');
  const send=document.querySelector('button[data-qa="chatik-do-send-message"]');
  const prev=document.querySelector('[data-qa="chat-input-preview"]');
  return {len: ta?ta.value.length:-1, sendDis: send?send.disabled:null, prev: prev?(prev.innerText||'').replace(/\\s+/g,' ').slice(0,150):null};
}""")
print(json.dumps(state, ensure_ascii=False))
# если кнопка активна — кликаем; иначе Enter
if state.get("sendDis") is False:
    page.click('button[data-qa="chatik-do-send-message"]')
else:
    ta.press("Enter")
page.wait_for_timeout(7000)
resp = s.context.request.get(f"https://chatik.hh.ru/chatik/api/chat_data?chatId={CID}&reason=connect&do_not_track_session_events=false", headers={"Accept":"application/json"})
items = (resp.json().get("chat",{}).get("messages") or {}).get("items",[])
own=[m for m in items[-5:] if str(m.get("participantId"))=="160893326"]
print("last own:", (own[-1].get("text") or "")[:80].replace("\n"," ") if own else "NONE")
ok=any("АИС Налог" in (m.get("text") or "") for m in own[-2:])
print("RESULT","OK" if ok else "FAIL")
json.dump({"status":"ok" if ok else "fail"}, open("/home/ubuntu/hh_bot/out/gnivc_letter_result.json","w"))
s.close()
