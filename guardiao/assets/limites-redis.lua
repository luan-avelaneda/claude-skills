-- Limite e cota para Redis, Valkey e Upstash. Atômico: o Redis executa o script inteiro de uma vez.
-- EVAL script 1 chave maximo segundos quantidade     -> 1 permitido, 0 negado
-- Chamadas: quantidade 1, segundos 60. Tokens de IA por dia: chave com a data, quantidade = tokens.
local maximo, segundos, qtd = tonumber(ARGV[1]), tonumber(ARGV[2]), tonumber(ARGV[3] or "1")
if not maximo or not segundos or segundos < 1 or not qtd or qtd < 1 then
  return redis.error_reply("parametros de limite invalidos")
end
local usado = tonumber(redis.call("GET", KEYS[1]) or "0")
if usado + qtd > maximo then return 0 end
redis.call("INCRBY", KEYS[1], qtd)
-- só na criação: renovar a cada chamada nunca deixaria a janela terminar
if usado == 0 then redis.call("EXPIRE", KEYS[1], segundos) end
return 1
