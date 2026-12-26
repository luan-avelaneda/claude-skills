// Webhook de pagamento (Mercado Pago) que combina com assets/pagamentos.sql. Só servidor.
// No Stripe, troque a verificação por stripe.webhooks.constructEvent(corpoBruto, assinatura, segredo).
// MODELO: confira os campos na documentação atual do provedor antes de usar.
import { createHmac, timingSafeEqual } from "node:crypto";

export function assinaturaValida(url: string, cabecalhos: Headers, segredo: string): boolean {
  if (!segredo) return false; // variável esquecida não pode virar porta aberta
  const partes = Object.fromEntries(
    (cabecalhos.get("x-signature") ?? "").split(",").map((p) => p.trim().split("=", 2) as [string, string]),
  );
  if (!partes.ts || !/^[0-9a-f]{64}$/i.test(partes.v1 ?? "")) return false;
  const id = new URL(url).searchParams.get("data.id")?.toLowerCase();
  const requisicao = cabecalhos.get("x-request-id");
  // campo ausente sai do texto assinado, como pede a documentação
  const texto = (id ? `id:${id};` : "") + (requisicao ? `request-id:${requisicao};` : "") + `ts:${partes.ts};`;
  const esperado = createHmac("sha256", segredo).update(texto).digest();
  return timingSafeEqual(esperado, Buffer.from(partes.v1, "hex"));
}

export type Pagamento = {
  id: string; status: string; pedido: string; valorCentavos: number; moeda: string;
  estornadoCentavos: number; producao: boolean;
};
export type Dependencias = {
  segredo: string;
  producao: boolean;
  /** Consulta a API do provedor com a chave secreta. O corpo do webhook não é confiável como fonte de valor. */
  consultar: (id: string) => Promise<Pagamento | null>;
  /** supabaseAdmin.rpc(nome, args) que LANÇA erro quando `error` vier preenchido. */
  rpc: (nome: string, args: Record<string, unknown>) => Promise<string>;
};

export async function receberWebhook(req: Request, d: Dependencias): Promise<Response> {
  if (!assinaturaValida(req.url, req.headers, d.segredo)) return new Response(null, { status: 401 });
  const id = new URL(req.url).searchParams.get("data.id");
  if (!id || !/^[\w-]{1,64}$/.test(id)) return new Response(null, { status: 400 });
  try {
    const p = await d.consultar(id);
    // pagamento de teste nunca libera produto de verdade
    // e cobrança feita por fora (sem pedido nosso) não é erro: 200 para o provedor não insistir
    if (!p || p.id !== id || p.producao !== d.producao || !/^[0-9a-f-]{36}$/i.test(p.pedido)) return new Response(null, { status: 200 });
    let r = "ignorado";
    if (p.status === "approved") {
      r = await d.rpc("confirmar_pagamento", {
        p_provedor: "mercadopago", p_evento: `${p.id}:approved`, p_provedor_id: p.id,
        p_pedido: p.pedido, p_valor: p.valorCentavos, p_moeda: p.moeda,
      });
    }
    if (p.estornadoCentavos > 0 || p.status === "refunded" || p.status === "charged_back") {
      r = await d.rpc("registrar_estorno", {
        p_provedor: "mercadopago", p_provedor_id: p.id,
        p_total_estornado: p.status === "refunded" ? Math.max(p.estornadoCentavos, p.valorCentavos) : p.estornadoCentavos,
        p_contestacao: p.status === "charged_back",
      });
    }
    // 409 faz o provedor reenviar: o pedido pode ainda não ter sido gravado
    return new Response(null, { status: r === "desconhecido" ? 409 : 200 });
  } catch {
    return new Response(null, { status: 500 }); // sem detalhe para fora; registre no seu log sem dado pessoal
  }
}
