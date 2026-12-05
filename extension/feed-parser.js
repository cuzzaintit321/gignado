// Restricted RSS 2.0 subset: plain item title, link and optional description.
globalThis.GigFeeds={
 parse(text,format){
 if(text.length>2000000)throw Error('Feed exceeds 2 MB');
 if(format==='json'){const data=JSON.parse(text);if(!Array.isArray(data))throw Error('Expected JSON array');return data;}
 if(/<!DOCTYPE|<!ENTITY/i.test(text))throw Error('DTD and entities are not supported');
 if(!/<rss(?:\s|>)/i.test(text))throw Error('Expected RSS 2.0');
 const decode=s=>s.replace(/<!\[CDATA\[([\s\S]*?)\]\]>/g,'$1').replace(/<[^>]*>/g,' ').replace(/&(amp|lt|gt|quot|apos);/g,(_,k)=>({amp:'&',lt:'<',gt:'>',quot:'"',apos:"'"}[k])).trim();
 const out=[];
 for(const m of text.matchAll(/<item(?:\s[^>]*)?>([\s\S]*?)<\/item>/gi)){
 const field=k=>decode(m[1].match(new RegExp('<'+k+'(?:\\s[^>]*)?>([\\s\\S]*?)<\\/'+k+'>','i'))?.[1]||'');
 const title=field('title'),url=field('link'),desc=field('description');
 // Only explicit USD payout labels, never arbitrary dollar amounts or hourly rates.
 const pay=(title+' '+desc).match(/\b(?:payout|reward|compensation)\s*:\s*(?:USD\s*\$?|US\$)\s*(\d+(?:\.\d{1,2})?)(?![\d,]|\.\d|\s*(?:\/|per\b|an?\s+hour\b))/i);
 if(!title||!url||!pay)continue;
 const duration=(title+' '+desc).match(/\bduration\s*:\s*(\d+)\s*(?:min(?:utes?)?)\b/i);
 out.push({id:field('guid')||url,title,url,amount:Number(pay[1]),minutes:duration?Number(duration[1]):null});
 if(out.length>=500)break;
 }return out;
 }
};