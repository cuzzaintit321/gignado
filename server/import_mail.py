"""Import explicit USD opportunities from a dedicated, user-selected IMAP folder."""
import os, imaplib, email, re, json, urllib.request, ssl
from email import policy
from urllib.parse import urlsplit

providers={"prolific.com":"prolific","respondent.io":"respondent","usertesting.com":"usertesting","userinterviews.com":"userinterviews","cloudresearch.com":"connect"}
def parse(msg):
    sender=email.utils.parseaddr(msg.get("From",""))[1].lower().split("@")[-1]
    provider=next((p for h,p in providers.items() if sender==h or sender.endswith("."+h)),None)
    if not provider:return None
    part=msg.get_body(preferencelist=("plain",))
    if not part:return None
    body=part.get_content()
    reward=re.search(r"(?:reward|payout|compensation|incentive|payment)\s*[:\-]?\s*(?:USD\s*\$?|US\$)\s*(\d+(?:\.\d{1,2})?)",body,re.I)
    if not reward:return None
    for raw in re.findall(r"https://[^\s<>\"]+",body):
        url=raw.rstrip(".,);")
        host=urlsplit(url).hostname or ""
        if any(p==provider and (host==h or host.endswith("."+h)) for h,p in providers.items()):
            if not re.search(r"study|studies|project|research|test|opportunit|participant",urlsplit(url).path,re.I):continue
            return dict(provider=provider,title=str(msg.get("Subject","Invitation"))[:300],url=url,amount=float(reward.group(1)))
    return None

def main():
    token=os.environ["GIGNADO_FEED_TOKEN"]
    folder=os.environ["GIGNADO_IMAP_FOLDER"]
    if folder.upper()=="INBOX":raise ValueError("Use a dedicated invitation folder, not INBOX")
    with imaplib.IMAP4_SSL(os.environ["GIGNADO_IMAP_HOST"],ssl_context=ssl.create_default_context(),timeout=20) as mail:
        mail.login(os.environ["GIGNADO_IMAP_USER"],os.environ["GIGNADO_IMAP_PASSWORD"])
        if mail.select(folder,readonly=True)[0]!="OK":raise RuntimeError("Cannot open invitation folder")
        status,data=mail.uid("search",None,"ALL")
        if status!="OK":raise RuntimeError("Search failed")
        count=0
        for uid in data[0].split()[-100:]:
            status,parts=mail.uid("fetch",uid,"(BODY.PEEK[])")
            if status!="OK":continue
            raw=next((x[1] for x in parts if isinstance(x,tuple)),None)
            if not raw or len(raw)>1000000:continue
            item=parse(email.message_from_bytes(raw,policy=policy.default))
            if not item:continue
            req=urllib.request.Request("http://127.0.0.1:8091/v1/invitations",data=json.dumps(item).encode(),headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"})
            with urllib.request.urlopen(req,timeout=10) as res:res.read()
            count+=1
        print("Matching invitations submitted:",count)
if __name__=="__main__":main()
