import re
RULES=[
 ("主动","暂停",r"别打扰|不要打扰|别再主动|不要主动|先安静|别吵|安静模式|勿扰模式"),
 ("主动","积极",r"多找我聊|多陪我聊|经常找我|多主动"),
 ("主动","正常",r"解除勿扰|恢复主动|可以找我聊|可以打扰|取消勿扰|恢复聊天"),
 ("主动","少说",r"少找我|少打扰|少主动"),
 ("表达","简短",r"简短一点|说短点|简洁点|简单说|少说点|说话简短"),
 ("表达","详细",r"详细一点|详细说|多说一点|说详细"),
 ("陪伴","倾听",r"只想倾诉|只想让你听|不要建议|不用给建议|别给建议|只听我说"),
 ("陪伴","建议",r"多给建议|我喜欢听建议|希望你给建议")]
def update_profile(store,k,text):
    for key,value,pattern in RULES:
        if re.search(pattern,text):
            store.store(k,"用户偏好",key,value)
            return {"暂停":"好，我先安静下来。说“恢复主动聊天”就能重新开启。","正常":"好，可以主动找你聊天了。","积极":"好，我会多找些合适的机会和你聊。","少说":"好的，我会减少主动打扰。","简短":"好，我说简短些。","详细":"好的，我会多解释一些。","倾听":"我会先听你说，不急着给建议。","建议":"好，需要时我会给些具体建议。"}[value]
def prefs(store,k):
    return {r["topic"]:r["content"] for r in store.rows(k,"用户偏好")}
def observe(store,k,feedback):
    prior=store.get(k,"feedback",{})
    elapsed=max(0,store.clock()-prior.get("at",store.clock()))
    decay=.5**(elapsed/(14*86400))
    yes=prior.get("yes",0)*decay+(feedback=="延续")
    skip=prior.get("skip",0)*decay+(feedback=="未回应")
    n=yes+skip
    estimate=.5 if n<2.9 else (3+yes)/(6+n)
    store.set(k,"feedback",dict(yes=yes,skip=skip,estimate=estimate,confidence=n/(n+6),count=prior.get("count",0)+1,
                                     at=store.clock(),source="互动观察",confirmed=False))
