// Checks the encrypted pack format in app/static/packs.js, using Node's built-in Web Crypto (the same API browsers use).
//   node tools/check_packs.mjs
import { readFileSync } from "node:fs";
import vm from "node:vm";

vm.runInThisContext(readFileSync(new URL("../app/static/packs.js", import.meta.url), "utf8"));
const { sealPack, openPack, newPassphrase, isSealedPack } = vm.runInThisContext("({ sealPack, openPack, newPassphrase, isSealedPack })");
let passed = 0;
const check = (name, ok) => { if (!ok) throw new Error("FAILED: " + name); passed++; };
const refuses = async (promise, words) => { try { await promise; return false; } catch (e) { return e.message.includes(words); } };

const phrase = newPassphrase();
check("passphrases are 6 groups of 4 readable characters", /^([A-HJ-NP-Z2-9]{4}-){5}[A-HJ-NP-Z2-9]{4}$/.test(phrase));
check("passphrases differ each time", newPassphrase() !== phrase);

const pack = new TextEncoder().encode(JSON.stringify({ format: "assure18-requests", requests: Array(200).fill({ title: "Access review records" }) }));
const sealed = await sealPack(pack, phrase);
check("sealed packs are recognised", isSealedPack(sealed) && !isSealedPack(pack));
check("request packs are compressed", sealed.length < pack.length / 5);
check("the contents can't be read without the passphrase", !new TextDecoder().decode(sealed).includes("Access review"));
check("the right passphrase opens it", new TextDecoder().decode(await openPack(sealed, phrase)) === new TextDecoder().decode(pack));
check("case, spaces and dashes don't matter", (await openPack(sealed, phrase.toLowerCase().replaceAll("-", " "))).length === pack.length);
check("the wrong passphrase is refused", await refuses(openPack(sealed, newPassphrase()), "didn't open this pack"));
for (const [where, at] of [["contents", sealed.length - 40], ["tag", sealed.length - 1], ["salt", 12], ["iv", 30], ["flags", 8]]) {
  const changed = sealed.slice(); changed[at] ^= 1;
  check(`a changed byte in the ${where} is refused`, await refuses(openPack(changed, phrase), "didn't open this pack"));
}
check("a cut-short file is refused", await refuses(openPack(sealed.slice(0, sealed.length - 5), phrase), "didn't open this pack"));
check("short passphrases are refused", await refuses(sealPack(pack, "ABCD-EFGH"), "too short"));
check("the same pack seals differently each time", (await sealPack(pack, phrase)).join() !== sealed.join());

const zip = new Uint8Array(20 * 1024 * 1024);  // a 20 MB response pack, already compressed
for (let at = 0; at < zip.length; at += 65536) crypto.getRandomValues(zip.subarray(at, at + 65536));
const big = await sealPack(zip, phrase, false);
check("response packs aren't compressed twice", big.length === zip.length + 37 + 16);
const back = await openPack(big, phrase);
check("a 20 MB pack comes back byte for byte", back.length === zip.length && back.every((b, i) => b === zip[i]));
console.log(`Packs: ${passed} checks passed`);
