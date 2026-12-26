import { test } from "node:test";
import assert from "node:assert/strict";
import { createHmac } from "node:crypto";
import { assinaturaValida, receberWebhook, type Pagamento } from "../assets/webhook-pagamento.ts";

const S = "segredo-de-teste";
const assinar = (id: string, s = S, ts = "1742505638683") => ({
  "x-request-id": "r1", "x-signature": `ts=${ts},v1=${createHmac("sha256", s).update(`id:${id.toLowerCase()};request-id:r1;ts:${ts};`).digest("hex")}`,
});
const req = (id: string, h: Record<string, string>) => new Request(`https://x.test/w?data.id=${id}&type=payment`, { method: "POST", headers: h, body: '{"valor":1}' });
const pago: Pagamento = { id: "9", status: "approved", pedido: "11111111-1111-1111-1111-111111111111", valorCentavos: 5000, moeda: "BRL", estornadoCentavos: 0, producao: true };
async function roda(p: Partial<Pagamento> | null, h = assinar("9"), resposta = "confirmado", segredo = S) {
  const chamadas: [string, Record<string, unknown>][] = [];
  const r = await receberWebhook(req("9", h), { segredo, producao: true,
    consultar: async () => (p ? { ...pago, ...p } : null), rpc: async (n, a) => { chamadas.push([n, a]); if (resposta === "erro") throw new Error("banco"); return resposta; } });
  return { status: r.status, chamadas };
}

test("assinatura: aceita a certa e recusa falsa, de outro id, vazia e sem segredo", () => {
  const v = (id: string, h: Record<string, string>, s = S) => assinaturaValida(req(id, h).url, new Headers(h), s);
  assert.equal(v("ABC1", assinar("ABC1")), true);
  assert.equal(v("9", assinar("8")), false);
  assert.equal(v("9", assinar("9", "outro")), false);
  assert.equal(v("9", {}), false);
  assert.equal(v("9", { "x-signature": "ts=1,v1=zz" }), false);
  assert.equal(v("9", assinar("9", "x"), ""), false);
});
test("sem assinatura não toca no banco", async () => {
  const r = await roda({}, {} as never); assert.equal(r.status, 401); assert.equal(r.chamadas.length, 0);
});
test("aprovado usa o valor da API, não o do corpo", async () => {
  const r = await roda({}); assert.equal(r.status, 200); assert.equal(r.chamadas[0][1].p_valor, 5000);
});
test("pendente, recusado e pagamento de teste não liberam", async () => {
  for (const p of [{ status: "pending" }, { status: "rejected" }, { producao: false }, { pedido: "" }, null])
    assert.equal((await roda(p)).chamadas.length, 0);
});
test("estorno e contestação são registrados", async () => {
  const e = await roda({ status: "refunded" }); assert.equal(e.chamadas[0][0], "registrar_estorno"); assert.equal(e.chamadas[0][1].p_total_estornado, 5000);
  assert.equal((await roda({ status: "charged_back" })).chamadas[0][1].p_contestacao, true);
});
test("pedido ainda não gravado ou banco fora: provedor tenta de novo", async () => {
  assert.equal((await roda({}, assinar("9"), "desconhecido")).status, 409);
  assert.equal((await roda({}, assinar("9"), "erro")).status, 500);
});
