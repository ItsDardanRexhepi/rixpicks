import * as acorn from "acorn";
function blocks(html) {
  const re = /<script>([\s\S]*?)<\/script>/g, out = []; let m;
  while ((m = re.exec(html))) out.push(m[1]);
  return out;
}
export default {
  async fetch(req) {
    if (req.method !== "POST") return new Response("gate-parse", { status: 200 });
    const html = await req.text();
    const bs = blocks(html), errors = [];
    bs.forEach((code, i) => {
      try { acorn.parse("(function(){" + code + "\n})", { ecmaVersion: "latest", sourceType: "script" }); }
      catch (e) { errors.push({ block: i, msg: String(e.message).slice(0, 120) }); }
    });
    return Response.json({ n: bs.length, ok: errors.length === 0 && bs.length > 0, errors });
  },
};
