/* AXIA NATIVE C99 - gerado por axia_c0/Axia Core (deterministico) */
/* AXIA-BLAKE3: 626b00e27ac29ff3a4122ad8538045e91fcbbb03349fa9535be62088697f73b5 */
#include "axia_native.h"

static AxVal ax_fn_ax_normalizar_fonte(AxVal v_src);
static AxVal ax_fn_compilar_texto(AxVal v_fonte);
static AxVal ax_fn_principais(void);
static AxVal ax_fn_ax_tok_e(AxVal v_toks, AxVal v_pos);
static AxVal ax_fn_ax_c_escape(AxVal v_s);
static AxVal ax_fn_ax_pular_ate(AxVal v_toks, AxVal v_pos, AxVal v_alvo);
static AxVal ax_fn_ax_pular_colchetes(AxVal v_toks, AxVal v_pos, AxVal v_depth);
static AxVal ax_fn_ax_skip_tipo(AxVal v_toks, AxVal v_pos);
static AxVal ax_fn_ax_juntar_args(AxVal v_args);
static AxVal ax_fn_ax_montar_params(AxVal v_names);
static AxVal ax_fn_ax_wrap_bin(AxVal v_fname, AxVal v_l, AxVal v_r);
static AxVal ax_fn_ax_tem_nome(AxVal v_nomes, AxVal v_alvo);
static AxVal ax_fn_ax_montar_programa(AxVal v_protos, AxVal v_defs, AxVal v_nomes, AxVal v_hash);
static AxVal ax_fn_ax_call_cname(AxVal v_nome, AxVal v_argc);
static AxVal ax_fn_ax_eh_digito(AxVal v_c);
static AxVal ax_fn_ax_eh_letra(AxVal v_c);
static AxVal ax_fn_ax_eh_alnum(AxVal v_c);
static AxVal ax_fn_ax_eh_espaco(AxVal v_c);
static AxVal ax_fn_ax_eh_punct(AxVal v_c);
static AxVal ax_fn_ax_ler_string_rec(AxVal v_s, AxVal v_i, AxVal v_n, AxVal v_acc, AxVal v_esc);
static AxVal ax_fn_ax_ler_ident_rec(AxVal v_s, AxVal v_i, AxVal v_n, AxVal v_acc);
static AxVal ax_fn_ax_ler_num_rec(AxVal v_s, AxVal v_i, AxVal v_n, AxVal v_acc);
static AxVal ax_fn_ax_fim_linha(AxVal v_s, AxVal v_i, AxVal v_n);
static AxVal ax_fn_ax_operador2(AxVal v_s, AxVal v_i, AxVal v_n);
static AxVal ax_fn_ax_lex(AxVal v_s);
static AxVal ax_fn_ax_eh_ident_tok(AxVal v_t);
static AxVal ax_fn_ax_expect(AxVal v_toks, AxVal v_pos, AxVal v_esperado);
static AxVal ax_fn_ax_expect_ident_r(AxVal v_toks, AxVal v_pos);
static AxVal ax_fn_ax_p_call_args(AxVal v_toks, AxVal v_pos, AxVal v_acc, AxVal v_count);
static AxVal ax_fn_ax_p_list_elems(AxVal v_toks, AxVal v_pos, AxVal v_acc, AxVal v_count);
static AxVal ax_fn_ax_p_primary(AxVal v_toks, AxVal v_pos);
static AxVal ax_fn_ax_p_unary(AxVal v_toks, AxVal v_pos);
static AxVal ax_fn_ax_p_mul_tail(AxVal v_toks, AxVal v_pos, AxVal v_acc);
static AxVal ax_fn_ax_p_mul(AxVal v_toks, AxVal v_pos);
static AxVal ax_fn_ax_p_add_tail(AxVal v_toks, AxVal v_pos, AxVal v_acc);
static AxVal ax_fn_ax_p_add(AxVal v_toks, AxVal v_pos);
static AxVal ax_fn_ax_p_cmp_tail(AxVal v_toks, AxVal v_pos, AxVal v_acc);
static AxVal ax_fn_ax_p_cmp(AxVal v_toks, AxVal v_pos);
static AxVal ax_fn_ax_p_eq_tail(AxVal v_toks, AxVal v_pos, AxVal v_acc);
static AxVal ax_fn_ax_p_eq(AxVal v_toks, AxVal v_pos);
static AxVal ax_fn_ax_p_and_tail(AxVal v_toks, AxVal v_pos, AxVal v_acc);
static AxVal ax_fn_ax_p_and(AxVal v_toks, AxVal v_pos);
static AxVal ax_fn_ax_p_or_tail(AxVal v_toks, AxVal v_pos, AxVal v_acc);
static AxVal ax_fn_ax_p_or(AxVal v_toks, AxVal v_pos);
static AxVal ax_fn_ax_emit_expr(AxVal v_toks, AxVal v_pos);
static AxVal ax_fn_ax_parse_stmts(AxVal v_toks, AxVal v_pos, AxVal v_acc);
static AxVal ax_fn_ax_parse_bloco_r(AxVal v_toks, AxVal v_pos);
static AxVal ax_fn_ax_parse_if_stmt(AxVal v_toks, AxVal v_pos);
static AxVal ax_fn_ax_parse_stmt(AxVal v_toks, AxVal v_pos);
static AxVal ax_fn_ax_parse_anotacoes(AxVal v_toks, AxVal v_pos, AxVal v_mz);
static AxVal ax_fn_ax_parse_param_loop(AxVal v_toks, AxVal v_pos, AxVal v_acc, AxVal v_count);
static AxVal ax_fn_ax_parse_params(AxVal v_toks, AxVal v_pos);
static AxVal ax_fn_ax_parse_fn(AxVal v_toks, AxVal v_pos, AxVal v_mz);
static AxVal ax_fn_ax_parse_top(AxVal v_toks, AxVal v_pos, AxVal v_protos, AxVal v_defs, AxVal v_nomes, AxVal v_hash);
static AxVal ax_fn_ax_parse_programa(AxVal v_toks, AxVal v_hash);
static AxVal ax_fn_ax_anotacao_valida(AxVal v_n);
static AxVal ax_fn_ax_eh_builtin_simples(AxVal v_n);
static AxVal ax_fn_ax_eh_builtin_sistema(AxVal v_n);
static AxVal ax_fn_ax_tipo_base_valido(AxVal v_b);
static AxVal ax_fn_ax_verificar_mul_zero(AxVal v_toks, AxVal v_inicio);
static AxVal ax_fn_ax_tipo_risco(AxVal v_t);
static AxVal ax_fn_ax_coletar_riscos(AxVal v_toks);
static AxVal ax_fn_ax_contar_token(AxVal v_toks, AxVal v_alvo);
static AxVal ax_fn_ax_tem_token(AxVal v_toks, AxVal v_alvo);
static AxVal ax_fn_ax_span_contem(AxVal v_toks, AxVal v_ini, AxVal v_fim, AxVal v_alvo);
static AxVal ax_fn_ax_fim_ate_ponto_e_virgula(AxVal v_toks, AxVal v_pos);
static AxVal ax_fn_ax_eh_tipo_confiavel(AxVal v_t);
static AxVal ax_fn_ax_verificar_proveniencia(AxVal v_toks);

static AxVal ax_fn_ax_normalizar_fonte(AxVal v_src) {
  AxVal v_n = ax_bi_tamanho_texto(v_src);
  AxVal v_base = v_src;
  if (ax_truthy(ax_and(ax_and(ax_and(ax_ge(v_n, ax_int(3)), ax_eq(ax_bi_codigo_caractere(v_src, ax_int(0)), ax_int(239))), ax_eq(ax_bi_codigo_caractere(v_src, ax_int(1)), ax_int(187))), ax_eq(ax_bi_codigo_caractere(v_src, ax_int(2)), ax_int(191))))) {
  v_base = ax_bi_subtexto(v_src, ax_int(3), v_n);
  }
  AxVal v_sem_crlf = ax_bi_substituir(v_base, ax_str("\r\n"), ax_str("\n"));
  return ax_bi_substituir(v_sem_crlf, ax_str("\r"), ax_str("\n"));
  return ax_unit();
}

static AxVal ax_fn_compilar_texto(AxVal v_fonte) {
  AxVal v_norm = ax_fn_ax_normalizar_fonte(v_fonte);
  AxVal v_toks = ax_fn_ax_lex(v_norm);
  (void)(ax_fn_ax_verificar_proveniencia(v_toks));
  AxVal v_digest = ax_bi_blake3_texto(v_norm);
  return ax_fn_ax_parse_programa(v_toks, v_digest);
  return ax_unit();
}

static AxVal ax_fn_principais(void) {
  AxVal v_args = ax_bi_argumentos();
  if (ax_truthy(ax_eq(ax_bi_lista_tamanho(v_args), ax_int(0)))) {
  (void)(ax_bi_falhar(ax_str("uso: axia_stage2 compile <fonte.ax> -o <saida.c>")));
  }
  AxVal v_cmd = ax_bi_texto(ax_bi_lista_obter(v_args, ax_int(0)));
  if (ax_truthy(ax_eq(v_cmd, ax_str("version")))) {
  (void)(ax_bi_imprimir1(ax_str("axia_stage2 0.6.1")));
  return ax_unit();
  }
  if (ax_truthy(ax_eq(v_cmd, ax_str("check")))) {
  if (ax_truthy(ax_lt(ax_bi_lista_tamanho(v_args), ax_int(2)))) {
  (void)(ax_bi_falhar(ax_str("check exige <fonte.ax>")));
  }
  AxVal v_fonte = ax_bi_sistema_ler_texto(ax_bi_texto(ax_bi_lista_obter(v_args, ax_int(1))));
  AxVal v_c = ax_fn_compilar_texto(v_fonte);
  if (ax_truthy(ax_eq(ax_bi_tamanho_texto(v_c), ax_int(0)))) {
  (void)(ax_bi_falhar(ax_str("saida vazia")));
  }
  (void)(ax_bi_imprimir1(ax_str("status: OK")));
  return ax_unit();
  }
  if (ax_truthy(ax_eq(v_cmd, ax_str("compile")))) {
  if (ax_truthy(ax_lt(ax_bi_lista_tamanho(v_args), ax_int(3)))) {
  (void)(ax_bi_falhar(ax_str("compile exige <fonte.ax> <saida.c>")));
  }
  AxVal v_src_path = ax_bi_texto(ax_bi_lista_obter(v_args, ax_int(1)));
  AxVal v_out_path = ax_str("");
  if (ax_truthy(ax_and(ax_ge(ax_bi_lista_tamanho(v_args), ax_int(4)), ax_eq(ax_bi_texto(ax_bi_lista_obter(v_args, ax_int(2))), ax_str("-o"))))) {
  v_out_path = ax_bi_texto(ax_bi_lista_obter(v_args, ax_int(3)));
  } else {
  v_out_path = ax_bi_texto(ax_bi_lista_obter(v_args, ax_int(2)));
  }
  AxVal v_fonte = ax_bi_sistema_ler_texto(v_src_path);
  AxVal v_c = ax_fn_compilar_texto(v_fonte);
  (void)(ax_bi_sistema_salvar_dados(v_out_path, v_c));
  return ax_unit();
  }
  (void)(ax_bi_falhar(ax_str("comando invalido")));
  return ax_unit();
  return ax_unit();
}

static AxVal ax_fn_ax_tok_e(AxVal v_toks, AxVal v_pos) {
  if (ax_truthy(ax_and(ax_ge(v_pos, ax_int(0)), ax_lt(v_pos, ax_bi_lista_tamanho(v_toks))))) {
  return ax_bi_texto(ax_bi_lista_obter(v_toks, v_pos));
  }
  return ax_str("<EOF>");
  return ax_unit();
}

static AxVal ax_fn_ax_c_escape(AxVal v_s) {
  AxVal v_n = ax_bi_tamanho_texto(v_s);
  AxVal v_out = ax_str("");
  { AxVal __it = ax_bi_intervalo(ax_int(0), v_n); for (long long __ix = 0; ax_truthy(ax_lt(ax_int(__ix), ax_int(ax_list_len(__it)))); __ix = __ix + 1) { AxVal v_i = ax_list_get(__it, ax_int(__ix));
  AxVal v_c = ax_bi_codigo_caractere(v_s, v_i);
  if (ax_truthy(ax_eq(v_c, ax_int(92)))) {
  v_out = ax_add(v_out, ax_str("\\\\"));
  } else {
  if (ax_truthy(ax_eq(v_c, ax_int(34)))) {
  v_out = ax_add(v_out, ax_str("\\\""));
  } else {
  if (ax_truthy(ax_eq(v_c, ax_int(10)))) {
  v_out = ax_add(v_out, ax_str("\\n"));
  } else {
  if (ax_truthy(ax_eq(v_c, ax_int(13)))) {
  v_out = ax_add(v_out, ax_str("\\r"));
  } else {
  if (ax_truthy(ax_eq(v_c, ax_int(9)))) {
  v_out = ax_add(v_out, ax_str("\\t"));
  } else {
  v_out = ax_add(v_out, ax_bi_caractere_codigo(v_c));
  }
  }
  }
  }
  }
  } }
  return v_out;
  return ax_unit();
}

static AxVal ax_fn_ax_pular_ate(AxVal v_toks, AxVal v_pos, AxVal v_alvo) {
  if (ax_truthy(ax_eq(ax_fn_ax_tok_e(v_toks, v_pos), ax_str("<EOF>")))) {
  (void)(ax_bi_falhar(ax_str("token alvo nao encontrado")));
  }
  if (ax_truthy(ax_eq(ax_fn_ax_tok_e(v_toks, v_pos), v_alvo))) {
  return v_pos;
  }
  return ax_fn_ax_pular_ate(v_toks, ax_add(v_pos, ax_int(1)), v_alvo);
  return ax_unit();
}

static AxVal ax_fn_ax_pular_colchetes(AxVal v_toks, AxVal v_pos, AxVal v_depth) {
  if (ax_truthy(ax_le(v_depth, ax_int(0)))) {
  return v_pos;
  }
  AxVal v_t = ax_fn_ax_tok_e(v_toks, v_pos);
  if (ax_truthy(ax_eq(v_t, ax_str("<EOF>")))) {
  (void)(ax_bi_falhar(ax_str("tipo com '[' nao fechado")));
  }
  if (ax_truthy(ax_eq(v_t, ax_str("[")))) {
  return ax_fn_ax_pular_colchetes(v_toks, ax_add(v_pos, ax_int(1)), ax_add(v_depth, ax_int(1)));
  }
  if (ax_truthy(ax_eq(v_t, ax_str("]")))) {
  return ax_fn_ax_pular_colchetes(v_toks, ax_add(v_pos, ax_int(1)), ax_sub(v_depth, ax_int(1)));
  }
  return ax_fn_ax_pular_colchetes(v_toks, ax_add(v_pos, ax_int(1)), v_depth);
  return ax_unit();
}

static AxVal ax_fn_ax_skip_tipo(AxVal v_toks, AxVal v_pos) {
  AxVal v_base = ax_fn_ax_tok_e(v_toks, v_pos);
  if (ax_truthy(ax_not(ax_fn_ax_tipo_base_valido(v_base)))) {
  (void)(ax_bi_falhar(ax_str("tipo desconhecido")));
  }
  if (ax_truthy(ax_eq(ax_fn_ax_tok_e(v_toks, ax_add(v_pos, ax_int(1))), ax_str("[")))) {
  return ax_fn_ax_pular_colchetes(v_toks, ax_add(v_pos, ax_int(2)), ax_int(1));
  }
  return ax_add(v_pos, ax_int(1));
  return ax_unit();
}

static AxVal ax_fn_ax_juntar_args(AxVal v_args) {
  AxVal v_n = ax_bi_lista_tamanho(v_args);
  AxVal v_out = ax_str("");
  AxVal v_i = ax_int(0);
  { AxVal __it = v_args; for (long long __ix = 0; ax_truthy(ax_lt(ax_int(__ix), ax_int(ax_list_len(__it)))); __ix = __ix + 1) { AxVal v_a = ax_list_get(__it, ax_int(__ix));
  if (ax_truthy(ax_gt(v_i, ax_int(0)))) {
  v_out = ax_add(v_out, ax_str(", "));
  }
  v_out = ax_add(v_out, ax_bi_texto(v_a));
  v_i = ax_add(v_i, ax_int(1));
  } }
  return v_out;
  return ax_unit();
}

static AxVal ax_fn_ax_montar_params(AxVal v_names) {
  if (ax_truthy(ax_eq(ax_bi_lista_tamanho(v_names), ax_int(0)))) {
  return ax_str("void");
  }
  AxVal v_out = ax_str("");
  AxVal v_i = ax_int(0);
  { AxVal __it = v_names; for (long long __ix = 0; ax_truthy(ax_lt(ax_int(__ix), ax_int(ax_list_len(__it)))); __ix = __ix + 1) { AxVal v_nm = ax_list_get(__it, ax_int(__ix));
  if (ax_truthy(ax_gt(v_i, ax_int(0)))) {
  v_out = ax_add(v_out, ax_str(", "));
  }
  v_out = ax_add(ax_add(v_out, ax_str("AxVal v_")), ax_bi_texto(v_nm));
  v_i = ax_add(v_i, ax_int(1));
  } }
  return v_out;
  return ax_unit();
}

static AxVal ax_fn_ax_wrap_bin(AxVal v_fname, AxVal v_l, AxVal v_r) {
  return ax_add(ax_add(ax_add(ax_add(ax_add(v_fname, ax_str("(")), v_l), ax_str(", ")), v_r), ax_str(")"));
  return ax_unit();
}

static AxVal ax_fn_ax_tem_nome(AxVal v_nomes, AxVal v_alvo) {
  AxVal v_achou = ax_bool(0);
  { AxVal __it = v_nomes; for (long long __ix = 0; ax_truthy(ax_lt(ax_int(__ix), ax_int(ax_list_len(__it)))); __ix = __ix + 1) { AxVal v_nm = ax_list_get(__it, ax_int(__ix));
  if (ax_truthy(ax_eq(ax_bi_texto(v_nm), v_alvo))) {
  v_achou = ax_bool(1);
  }
  } }
  return v_achou;
  return ax_unit();
}

static AxVal ax_fn_ax_montar_programa(AxVal v_protos, AxVal v_defs, AxVal v_nomes, AxVal v_hash) {
  AxVal v_entry = ax_str("");
  if (ax_truthy(ax_fn_ax_tem_nome(v_nomes, ax_str("principais")))) {
  v_entry = ax_str("principais");
  } else {
  if (ax_truthy(ax_fn_ax_tem_nome(v_nomes, ax_str("main")))) {
  v_entry = ax_str("main");
  } else {
  (void)(ax_bi_falhar(ax_str("programa sem funcao principais/main")));
  }
  }
  AxVal v_out = ax_str("/* AXIA NATIVE C99 - gerado por axia_c0/Axia Core (deterministico) */\n");
  v_out = ax_add(ax_add(ax_add(v_out, ax_str("/* AXIA-BLAKE3: ")), v_hash), ax_str(" */\n"));
  v_out = ax_add(v_out, ax_str("#include \"axia_native.h\"\n\n"));
  { AxVal __it = v_protos; for (long long __ix = 0; ax_truthy(ax_lt(ax_int(__ix), ax_int(ax_list_len(__it)))); __ix = __ix + 1) { AxVal v_pr = ax_list_get(__it, ax_int(__ix));
  v_out = ax_add(ax_add(v_out, ax_bi_texto(v_pr)), ax_str("\n"));
  } }
  v_out = ax_add(v_out, ax_str("\n"));
  { AxVal __it = v_defs; for (long long __ix = 0; ax_truthy(ax_lt(ax_int(__ix), ax_int(ax_list_len(__it)))); __ix = __ix + 1) { AxVal v_df = ax_list_get(__it, ax_int(__ix));
  v_out = ax_add(ax_add(v_out, ax_bi_texto(v_df)), ax_str("\n\n"));
  } }
  v_out = ax_add(ax_add(ax_add(v_out, ax_str("int main(int argc, char **argv) {\n  ax_set_args(argc, argv);\n  AxVal __ret = ax_fn_")), v_entry), ax_str("();\n  ax_emit_result(__ret);\n  return 0;\n}\n"));
  return v_out;
  return ax_unit();
}

static AxVal ax_fn_ax_call_cname(AxVal v_nome, AxVal v_argc) {
  if (ax_truthy(ax_or(ax_eq(v_nome, ax_str("imprimir")), ax_eq(v_nome, ax_str("print"))))) {
  if (ax_truthy(ax_eq(v_argc, ax_int(0)))) {
  return ax_str("ax_bi_imprimir");
  }
  if (ax_truthy(ax_eq(v_argc, ax_int(1)))) {
  return ax_str("ax_bi_imprimir1");
  }
  if (ax_truthy(ax_eq(v_argc, ax_int(2)))) {
  return ax_str("ax_bi_imprimir2");
  }
  if (ax_truthy(ax_eq(v_argc, ax_int(3)))) {
  return ax_str("ax_bi_imprimir3");
  }
  return ax_str("ax_bi_imprimirN");
  }
  if (ax_truthy(ax_fn_ax_eh_builtin_simples(v_nome))) {
  return ax_add(ax_str("ax_bi_"), v_nome);
  }
  return ax_add(ax_str("ax_fn_"), v_nome);
  return ax_unit();
}

static AxVal ax_fn_ax_eh_digito(AxVal v_c) {
  return ax_and(ax_ge(v_c, ax_int(48)), ax_le(v_c, ax_int(57)));
  return ax_unit();
}

static AxVal ax_fn_ax_eh_letra(AxVal v_c) {
  return ax_or(ax_or(ax_and(ax_ge(v_c, ax_int(65)), ax_le(v_c, ax_int(90))), ax_and(ax_ge(v_c, ax_int(97)), ax_le(v_c, ax_int(122)))), ax_eq(v_c, ax_int(95)));
  return ax_unit();
}

static AxVal ax_fn_ax_eh_alnum(AxVal v_c) {
  return ax_or(ax_fn_ax_eh_letra(v_c), ax_fn_ax_eh_digito(v_c));
  return ax_unit();
}

static AxVal ax_fn_ax_eh_espaco(AxVal v_c) {
  return ax_or(ax_or(ax_or(ax_eq(v_c, ax_int(32)), ax_eq(v_c, ax_int(9))), ax_eq(v_c, ax_int(10))), ax_eq(v_c, ax_int(13)));
  return ax_unit();
}

static AxVal ax_fn_ax_eh_punct(AxVal v_c) {
  if (ax_truthy(ax_or(ax_or(ax_or(ax_or(ax_eq(v_c, ax_int(43)), ax_eq(v_c, ax_int(45))), ax_eq(v_c, ax_int(42))), ax_eq(v_c, ax_int(47))), ax_eq(v_c, ax_int(37))))) {
  return ax_bool(1);
  }
  if (ax_truthy(ax_or(ax_or(ax_or(ax_eq(v_c, ax_int(60)), ax_eq(v_c, ax_int(62))), ax_eq(v_c, ax_int(61))), ax_eq(v_c, ax_int(33))))) {
  return ax_bool(1);
  }
  if (ax_truthy(ax_or(ax_or(ax_or(ax_eq(v_c, ax_int(46)), ax_eq(v_c, ax_int(44))), ax_eq(v_c, ax_int(59))), ax_eq(v_c, ax_int(58))))) {
  return ax_bool(1);
  }
  if (ax_truthy(ax_or(ax_or(ax_or(ax_eq(v_c, ax_int(40)), ax_eq(v_c, ax_int(41))), ax_eq(v_c, ax_int(123))), ax_eq(v_c, ax_int(125))))) {
  return ax_bool(1);
  }
  if (ax_truthy(ax_or(ax_or(ax_eq(v_c, ax_int(91)), ax_eq(v_c, ax_int(93))), ax_eq(v_c, ax_int(64))))) {
  return ax_bool(1);
  }
  return ax_bool(0);
  return ax_unit();
}

static AxVal ax_fn_ax_ler_string_rec(AxVal v_s, AxVal v_i, AxVal v_n, AxVal v_acc, AxVal v_esc) {
  if (ax_truthy(ax_ge(v_i, v_n))) {
  (void)(ax_bi_falhar(ax_str("string literal nao fechada")));
  }
  AxVal v_c = ax_bi_codigo_caractere(v_s, v_i);
  if (ax_truthy(v_esc)) {
  AxVal v_add = ax_bi_caractere_codigo(v_c);
  if (ax_truthy(ax_eq(v_c, ax_int(110)))) {
  v_add = ax_str("\n");
  } else {
  if (ax_truthy(ax_eq(v_c, ax_int(116)))) {
  v_add = ax_str("\t");
  } else {
  if (ax_truthy(ax_eq(v_c, ax_int(114)))) {
  v_add = ax_str("\r");
  } else {
  if (ax_truthy(ax_eq(v_c, ax_int(34)))) {
  v_add = ax_str("\"");
  } else {
  if (ax_truthy(ax_eq(v_c, ax_int(92)))) {
  v_add = ax_str("\\");
  }
  }
  }
  }
  }
  return ax_fn_ax_ler_string_rec(v_s, ax_add(v_i, ax_int(1)), v_n, ax_add(v_acc, v_add), ax_bool(0));
  }
  if (ax_truthy(ax_eq(v_c, ax_int(92)))) {
  return ax_fn_ax_ler_string_rec(v_s, ax_add(v_i, ax_int(1)), v_n, v_acc, ax_bool(1));
  }
  if (ax_truthy(ax_eq(v_c, ax_int(34)))) {
  return ax_list_from(2, ax_bi_texto(ax_add(v_i, ax_int(1))), v_acc);
  }
  return ax_fn_ax_ler_string_rec(v_s, ax_add(v_i, ax_int(1)), v_n, ax_add(v_acc, ax_bi_caractere_codigo(v_c)), ax_bool(0));
  return ax_unit();
}

static AxVal ax_fn_ax_ler_ident_rec(AxVal v_s, AxVal v_i, AxVal v_n, AxVal v_acc) {
  if (ax_truthy(ax_and(ax_lt(v_i, v_n), ax_fn_ax_eh_alnum(ax_bi_codigo_caractere(v_s, v_i))))) {
  AxVal v_ch = ax_bi_caractere_codigo(ax_bi_codigo_caractere(v_s, v_i));
  return ax_fn_ax_ler_ident_rec(v_s, ax_add(v_i, ax_int(1)), v_n, ax_add(v_acc, v_ch));
  }
  return ax_list_from(2, ax_bi_texto(v_i), v_acc);
  return ax_unit();
}

static AxVal ax_fn_ax_ler_num_rec(AxVal v_s, AxVal v_i, AxVal v_n, AxVal v_acc) {
  if (ax_truthy(ax_and(ax_lt(v_i, v_n), ax_fn_ax_eh_digito(ax_bi_codigo_caractere(v_s, v_i))))) {
  AxVal v_ch = ax_bi_caractere_codigo(ax_bi_codigo_caractere(v_s, v_i));
  return ax_fn_ax_ler_num_rec(v_s, ax_add(v_i, ax_int(1)), v_n, ax_add(v_acc, v_ch));
  }
  if (ax_truthy(ax_and(ax_lt(v_i, v_n), ax_eq(ax_bi_codigo_caractere(v_s, v_i), ax_int(46))))) {
  if (ax_truthy(ax_and(ax_lt(ax_add(v_i, ax_int(1)), v_n), ax_fn_ax_eh_digito(ax_bi_codigo_caractere(v_s, ax_add(v_i, ax_int(1))))))) {
  (void)(ax_bi_falhar(ax_str("literal Real nao suportado no nucleo nativo")));
  }
  }
  return ax_list_from(2, ax_bi_texto(v_i), v_acc);
  return ax_unit();
}

static AxVal ax_fn_ax_fim_linha(AxVal v_s, AxVal v_i, AxVal v_n) {
  if (ax_truthy(ax_ge(v_i, v_n))) {
  return v_n;
  }
  if (ax_truthy(ax_eq(ax_bi_codigo_caractere(v_s, v_i), ax_int(10)))) {
  return ax_add(v_i, ax_int(1));
  }
  return ax_fn_ax_fim_linha(v_s, ax_add(v_i, ax_int(1)), v_n);
  return ax_unit();
}

static AxVal ax_fn_ax_operador2(AxVal v_s, AxVal v_i, AxVal v_n) {
  if (ax_truthy(ax_ge(ax_add(v_i, ax_int(1)), v_n))) {
  return ax_str("");
  }
  AxVal v_a = ax_bi_codigo_caractere(v_s, v_i);
  AxVal v_b = ax_bi_codigo_caractere(v_s, ax_add(v_i, ax_int(1)));
  if (ax_truthy(ax_and(ax_eq(v_a, ax_int(61)), ax_eq(v_b, ax_int(61))))) {
  return ax_str("==");
  }
  if (ax_truthy(ax_and(ax_eq(v_a, ax_int(33)), ax_eq(v_b, ax_int(61))))) {
  return ax_str("!=");
  }
  if (ax_truthy(ax_and(ax_eq(v_a, ax_int(60)), ax_eq(v_b, ax_int(61))))) {
  return ax_str("<=");
  }
  if (ax_truthy(ax_and(ax_eq(v_a, ax_int(62)), ax_eq(v_b, ax_int(61))))) {
  return ax_str(">=");
  }
  if (ax_truthy(ax_and(ax_eq(v_a, ax_int(38)), ax_eq(v_b, ax_int(38))))) {
  return ax_str("&&");
  }
  if (ax_truthy(ax_and(ax_eq(v_a, ax_int(124)), ax_eq(v_b, ax_int(124))))) {
  return ax_str("||");
  }
  if (ax_truthy(ax_and(ax_eq(v_a, ax_int(45)), ax_eq(v_b, ax_int(62))))) {
  return ax_str("->");
  }
  if (ax_truthy(ax_and(ax_eq(v_a, ax_int(63)), ax_eq(v_b, ax_int(63))))) {
  return ax_str("??");
  }
  return ax_str("");
  return ax_unit();
}

static AxVal ax_fn_ax_lex(AxVal v_s) {
  AxVal v_n = ax_bi_tamanho_texto(v_s);
  AxVal v_toks = ax_list_new();
  AxVal v_pular = ax_int(0);
  { AxVal __it = ax_bi_intervalo(ax_int(0), v_n); for (long long __ix = 0; ax_truthy(ax_lt(ax_int(__ix), ax_int(ax_list_len(__it)))); __ix = __ix + 1) { AxVal v_i = ax_list_get(__it, ax_int(__ix));
  if (ax_truthy(ax_ge(v_i, v_pular))) {
  AxVal v_c = ax_bi_codigo_caractere(v_s, v_i);
  if (ax_truthy(ax_fn_ax_eh_espaco(v_c))) {
  v_pular = ax_add(v_i, ax_int(1));
  } else {
  if (ax_truthy(ax_and(ax_and(ax_eq(v_c, ax_int(47)), ax_lt(ax_add(v_i, ax_int(1)), v_n)), ax_eq(ax_bi_codigo_caractere(v_s, ax_add(v_i, ax_int(1))), ax_int(47))))) {
  v_pular = ax_fn_ax_fim_linha(v_s, ax_add(v_i, ax_int(2)), v_n);
  } else {
  if (ax_truthy(ax_eq(v_c, ax_int(34)))) {
  AxVal v_r = ax_fn_ax_ler_string_rec(v_s, ax_add(v_i, ax_int(1)), v_n, ax_str(""), ax_bool(0));
  v_toks = ax_bi_lista_adicionar(v_toks, ax_add(ax_str("S:"), ax_bi_texto(ax_bi_lista_obter(v_r, ax_int(1)))));
  v_pular = ax_bi_inteiro(ax_bi_lista_obter(v_r, ax_int(0)));
  } else {
  if (ax_truthy(ax_fn_ax_eh_digito(v_c))) {
  AxVal v_r = ax_fn_ax_ler_num_rec(v_s, v_i, v_n, ax_str(""));
  v_toks = ax_bi_lista_adicionar(v_toks, ax_bi_texto(ax_bi_lista_obter(v_r, ax_int(1))));
  v_pular = ax_bi_inteiro(ax_bi_lista_obter(v_r, ax_int(0)));
  } else {
  if (ax_truthy(ax_fn_ax_eh_letra(v_c))) {
  AxVal v_r = ax_fn_ax_ler_ident_rec(v_s, v_i, v_n, ax_str(""));
  v_toks = ax_bi_lista_adicionar(v_toks, ax_bi_texto(ax_bi_lista_obter(v_r, ax_int(1))));
  v_pular = ax_bi_inteiro(ax_bi_lista_obter(v_r, ax_int(0)));
  } else {
  AxVal v_par = ax_fn_ax_operador2(v_s, v_i, v_n);
  if (ax_truthy(ax_neq(v_par, ax_str("")))) {
  v_toks = ax_bi_lista_adicionar(v_toks, v_par);
  v_pular = ax_add(v_i, ax_int(2));
  } else {
  if (ax_truthy(ax_fn_ax_eh_punct(v_c))) {
  v_toks = ax_bi_lista_adicionar(v_toks, ax_bi_caractere_codigo(v_c));
  v_pular = ax_add(v_i, ax_int(1));
  } else {
  (void)(ax_bi_falhar(ax_str("lexer: caractere invalido")));
  }
  }
  }
  }
  }
  }
  }
  }
  } }
  return ax_bi_lista_adicionar(v_toks, ax_str("<EOF>"));
  return ax_unit();
}

static AxVal ax_fn_ax_eh_ident_tok(AxVal v_t) {
  if (ax_truthy(ax_eq(ax_bi_tamanho_texto(v_t), ax_int(0)))) {
  return ax_bool(0);
  }
  if (ax_truthy(ax_eq(ax_bi_subtexto(v_t, ax_int(0), ax_int(2)), ax_str("S:")))) {
  return ax_bool(0);
  }
  AxVal v_c = ax_bi_codigo_caractere(v_t, ax_int(0));
  return ax_fn_ax_eh_letra(v_c);
  return ax_unit();
}

static AxVal ax_fn_ax_expect(AxVal v_toks, AxVal v_pos, AxVal v_esperado) {
  if (ax_truthy(ax_neq(ax_fn_ax_tok_e(v_toks, v_pos), v_esperado))) {
  (void)(ax_bi_falhar(ax_add(ax_str("token inesperado: esperado "), v_esperado)));
  }
  return ax_add(v_pos, ax_int(1));
  return ax_unit();
}

static AxVal ax_fn_ax_expect_ident_r(AxVal v_toks, AxVal v_pos) {
  AxVal v_t = ax_fn_ax_tok_e(v_toks, v_pos);
  if (ax_truthy(ax_not(ax_fn_ax_eh_ident_tok(v_t)))) {
  (void)(ax_bi_falhar(ax_str("identificador esperado")));
  }
  return ax_list_from(2, ax_bi_texto(ax_add(v_pos, ax_int(1))), v_t);
  return ax_unit();
}

static AxVal ax_fn_ax_p_call_args(AxVal v_toks, AxVal v_pos, AxVal v_acc, AxVal v_count) {
  AxVal v_t = ax_fn_ax_tok_e(v_toks, v_pos);
  if (ax_truthy(ax_eq(v_t, ax_str(")")))) {
  return ax_list_from(3, ax_bi_texto(ax_add(v_pos, ax_int(1))), v_acc, ax_bi_texto(v_count));
  }
  AxVal v_r = ax_fn_ax_emit_expr(v_toks, v_pos);
  AxVal v_code = ax_bi_texto(ax_bi_lista_obter(v_r, ax_int(1)));
  AxVal v_np = ax_bi_inteiro(ax_bi_lista_obter(v_r, ax_int(0)));
  AxVal v_acc2 = v_code;
  if (ax_truthy(ax_gt(v_count, ax_int(0)))) {
  v_acc2 = ax_add(ax_add(v_acc, ax_str(", ")), v_code);
  }
  if (ax_truthy(ax_eq(ax_fn_ax_tok_e(v_toks, v_np), ax_str(",")))) {
  return ax_fn_ax_p_call_args(v_toks, ax_add(v_np, ax_int(1)), v_acc2, ax_add(v_count, ax_int(1)));
  }
  if (ax_truthy(ax_eq(ax_fn_ax_tok_e(v_toks, v_np), ax_str(")")))) {
  return ax_list_from(3, ax_bi_texto(ax_add(v_np, ax_int(1))), v_acc2, ax_bi_texto(ax_add(v_count, ax_int(1))));
  }
  (void)(ax_bi_falhar(ax_str("esperado ',' ou ')' na chamada")));
  return ax_list_from(3, ax_bi_texto(v_np), v_acc2, ax_bi_texto(ax_add(v_count, ax_int(1))));
  return ax_unit();
}

static AxVal ax_fn_ax_p_list_elems(AxVal v_toks, AxVal v_pos, AxVal v_acc, AxVal v_count) {
  AxVal v_t = ax_fn_ax_tok_e(v_toks, v_pos);
  if (ax_truthy(ax_eq(v_t, ax_str("]")))) {
  return ax_list_from(3, ax_bi_texto(ax_add(v_pos, ax_int(1))), v_acc, ax_bi_texto(v_count));
  }
  AxVal v_r = ax_fn_ax_emit_expr(v_toks, v_pos);
  AxVal v_code = ax_bi_texto(ax_bi_lista_obter(v_r, ax_int(1)));
  AxVal v_np = ax_bi_inteiro(ax_bi_lista_obter(v_r, ax_int(0)));
  AxVal v_acc2 = v_code;
  if (ax_truthy(ax_gt(v_count, ax_int(0)))) {
  v_acc2 = ax_add(ax_add(v_acc, ax_str(", ")), v_code);
  }
  if (ax_truthy(ax_eq(ax_fn_ax_tok_e(v_toks, v_np), ax_str(",")))) {
  return ax_fn_ax_p_list_elems(v_toks, ax_add(v_np, ax_int(1)), v_acc2, ax_add(v_count, ax_int(1)));
  }
  if (ax_truthy(ax_eq(ax_fn_ax_tok_e(v_toks, v_np), ax_str("]")))) {
  return ax_list_from(3, ax_bi_texto(ax_add(v_np, ax_int(1))), v_acc2, ax_bi_texto(ax_add(v_count, ax_int(1))));
  }
  (void)(ax_bi_falhar(ax_str("esperado ',' ou ']' na lista")));
  return ax_list_from(3, ax_bi_texto(v_np), v_acc2, ax_bi_texto(ax_add(v_count, ax_int(1))));
  return ax_unit();
}

static AxVal ax_fn_ax_p_primary(AxVal v_toks, AxVal v_pos) {
  AxVal v_t = ax_fn_ax_tok_e(v_toks, v_pos);
  if (ax_truthy(ax_eq(ax_bi_subtexto(v_t, ax_int(0), ax_int(2)), ax_str("S:")))) {
  AxVal v_val = ax_bi_subtexto(v_t, ax_int(2), ax_bi_tamanho_texto(v_t));
  return ax_list_from(2, ax_bi_texto(ax_add(v_pos, ax_int(1))), ax_add(ax_add(ax_str("ax_str(\""), ax_fn_ax_c_escape(v_val)), ax_str("\")")));
  }
  if (ax_truthy(ax_eq(v_t, ax_str("??")))) {
  return ax_list_from(2, ax_bi_texto(ax_add(v_pos, ax_int(1))), ax_str("ax_int(0)"));
  }
  if (ax_truthy(ax_or(ax_eq(v_t, ax_str("verdadeiro")), ax_eq(v_t, ax_str("true"))))) {
  return ax_list_from(2, ax_bi_texto(ax_add(v_pos, ax_int(1))), ax_str("ax_bool(1)"));
  }
  if (ax_truthy(ax_or(ax_eq(v_t, ax_str("falso")), ax_eq(v_t, ax_str("false"))))) {
  return ax_list_from(2, ax_bi_texto(ax_add(v_pos, ax_int(1))), ax_str("ax_bool(0)"));
  }
  if (ax_truthy(ax_and(ax_gt(ax_bi_tamanho_texto(v_t), ax_int(0)), ax_fn_ax_eh_digito(ax_bi_codigo_caractere(v_t, ax_int(0)))))) {
  return ax_list_from(2, ax_bi_texto(ax_add(v_pos, ax_int(1))), ax_add(ax_add(ax_str("ax_int("), v_t), ax_str(")")));
  }
  if (ax_truthy(ax_eq(v_t, ax_str("(")))) {
  AxVal v_r = ax_fn_ax_emit_expr(v_toks, ax_add(v_pos, ax_int(1)));
  AxVal v_np = ax_fn_ax_expect(v_toks, ax_bi_inteiro(ax_bi_lista_obter(v_r, ax_int(0))), ax_str(")"));
  return ax_list_from(2, ax_bi_texto(v_np), ax_bi_texto(ax_bi_lista_obter(v_r, ax_int(1))));
  }
  if (ax_truthy(ax_eq(v_t, ax_str("[")))) {
  AxVal v_r = ax_fn_ax_p_list_elems(v_toks, ax_add(v_pos, ax_int(1)), ax_str(""), ax_int(0));
  AxVal v_count = ax_bi_inteiro(ax_bi_lista_obter(v_r, ax_int(2)));
  if (ax_truthy(ax_eq(v_count, ax_int(0)))) {
  return ax_list_from(2, ax_bi_texto(ax_bi_inteiro(ax_bi_lista_obter(v_r, ax_int(0)))), ax_str("ax_list_new()"));
  }
  return ax_list_from(2, ax_bi_texto(ax_bi_inteiro(ax_bi_lista_obter(v_r, ax_int(0)))), ax_add(ax_add(ax_add(ax_add(ax_str("ax_list_from("), ax_bi_texto(v_count)), ax_str(", ")), ax_bi_texto(ax_bi_lista_obter(v_r, ax_int(1)))), ax_str(")")));
  }
  if (ax_truthy(ax_fn_ax_eh_ident_tok(v_t))) {
  AxVal v_name = v_t;
  AxVal v_p1 = ax_add(v_pos, ax_int(1));
  if (ax_truthy(ax_eq(ax_fn_ax_tok_e(v_toks, v_p1), ax_str(".")))) {
  AxVal v_metodo = ax_fn_ax_tok_e(v_toks, ax_add(v_p1, ax_int(1)));
  AxVal v_p2 = ax_add(v_p1, ax_int(2));
  if (ax_truthy(ax_neq(ax_fn_ax_tok_e(v_toks, v_p2), ax_str("(")))) {
  (void)(ax_bi_falhar(ax_str("chamada de metodo esperada apos '.'")));
  }
  if (ax_truthy(ax_neq(v_name, ax_str("sistema")))) {
  (void)(ax_bi_falhar(ax_str("namespace nao suportado")));
  }
  if (ax_truthy(ax_not(ax_fn_ax_eh_builtin_sistema(v_metodo)))) {
  (void)(ax_bi_falhar(ax_str("builtin de sistema desconhecido")));
  }
  AxVal v_a = ax_fn_ax_p_call_args(v_toks, ax_add(v_p2, ax_int(1)), ax_str(""), ax_int(0));
  return ax_list_from(2, ax_bi_texto(ax_bi_inteiro(ax_bi_lista_obter(v_a, ax_int(0)))), ax_add(ax_add(ax_add(ax_add(ax_str("ax_bi_sistema_"), v_metodo), ax_str("(")), ax_bi_texto(ax_bi_lista_obter(v_a, ax_int(1)))), ax_str(")")));
  }
  if (ax_truthy(ax_eq(ax_fn_ax_tok_e(v_toks, v_p1), ax_str("(")))) {
  AxVal v_a = ax_fn_ax_p_call_args(v_toks, ax_add(v_p1, ax_int(1)), ax_str(""), ax_int(0));
  AxVal v_argc = ax_bi_inteiro(ax_bi_lista_obter(v_a, ax_int(2)));
  AxVal v_cname = ax_fn_ax_call_cname(v_name, v_argc);
  AxVal v_joined = ax_bi_texto(ax_bi_lista_obter(v_a, ax_int(1)));
  if (ax_truthy(ax_eq(v_cname, ax_str("ax_bi_imprimirN")))) {
  return ax_list_from(2, ax_bi_texto(ax_bi_inteiro(ax_bi_lista_obter(v_a, ax_int(0)))), ax_add(ax_add(ax_add(ax_add(ax_str("ax_bi_imprimirN("), ax_bi_texto(v_argc)), ax_str(", ")), v_joined), ax_str(")")));
  }
  return ax_list_from(2, ax_bi_texto(ax_bi_inteiro(ax_bi_lista_obter(v_a, ax_int(0)))), ax_add(ax_add(ax_add(v_cname, ax_str("(")), v_joined), ax_str(")")));
  }
  return ax_list_from(2, ax_bi_texto(v_p1), ax_add(ax_str("v_"), v_name));
  }
  (void)(ax_bi_falhar(ax_str("expressao primaria invalida")));
  return ax_list_from(2, ax_bi_texto(v_pos), ax_str(""));
  return ax_unit();
}

static AxVal ax_fn_ax_p_unary(AxVal v_toks, AxVal v_pos) {
  AxVal v_t = ax_fn_ax_tok_e(v_toks, v_pos);
  if (ax_truthy(ax_eq(v_t, ax_str("-")))) {
  AxVal v_r = ax_fn_ax_p_unary(v_toks, ax_add(v_pos, ax_int(1)));
  return ax_list_from(2, ax_bi_texto(ax_bi_inteiro(ax_bi_lista_obter(v_r, ax_int(0)))), ax_add(ax_add(ax_str("ax_neg("), ax_bi_texto(ax_bi_lista_obter(v_r, ax_int(1)))), ax_str(")")));
  }
  if (ax_truthy(ax_eq(v_t, ax_str("!")))) {
  AxVal v_r = ax_fn_ax_p_unary(v_toks, ax_add(v_pos, ax_int(1)));
  return ax_list_from(2, ax_bi_texto(ax_bi_inteiro(ax_bi_lista_obter(v_r, ax_int(0)))), ax_add(ax_add(ax_str("ax_not("), ax_bi_texto(ax_bi_lista_obter(v_r, ax_int(1)))), ax_str(")")));
  }
  return ax_fn_ax_p_primary(v_toks, v_pos);
  return ax_unit();
}

static AxVal ax_fn_ax_p_mul_tail(AxVal v_toks, AxVal v_pos, AxVal v_acc) {
  AxVal v_t = ax_fn_ax_tok_e(v_toks, v_pos);
  if (ax_truthy(ax_or(ax_or(ax_eq(v_t, ax_str("*")), ax_eq(v_t, ax_str("/"))), ax_eq(v_t, ax_str("%"))))) {
  AxVal v_r = ax_fn_ax_p_unary(v_toks, ax_add(v_pos, ax_int(1)));
  AxVal v_rhs = ax_bi_texto(ax_bi_lista_obter(v_r, ax_int(1)));
  AxVal v_fname = ax_str("ax_mod");
  if (ax_truthy(ax_eq(v_t, ax_str("*")))) {
  v_fname = ax_str("ax_mul");
  } else {
  if (ax_truthy(ax_eq(v_t, ax_str("/")))) {
  v_fname = ax_str("ax_div");
  }
  }
  AxVal v_nxt = ax_fn_ax_wrap_bin(v_fname, v_acc, v_rhs);
  return ax_fn_ax_p_mul_tail(v_toks, ax_bi_inteiro(ax_bi_lista_obter(v_r, ax_int(0))), v_nxt);
  }
  return ax_list_from(2, ax_bi_texto(v_pos), v_acc);
  return ax_unit();
}

static AxVal ax_fn_ax_p_mul(AxVal v_toks, AxVal v_pos) {
  AxVal v_r = ax_fn_ax_p_unary(v_toks, v_pos);
  return ax_fn_ax_p_mul_tail(v_toks, ax_bi_inteiro(ax_bi_lista_obter(v_r, ax_int(0))), ax_bi_texto(ax_bi_lista_obter(v_r, ax_int(1))));
  return ax_unit();
}

static AxVal ax_fn_ax_p_add_tail(AxVal v_toks, AxVal v_pos, AxVal v_acc) {
  AxVal v_t = ax_fn_ax_tok_e(v_toks, v_pos);
  if (ax_truthy(ax_or(ax_eq(v_t, ax_str("+")), ax_eq(v_t, ax_str("-"))))) {
  AxVal v_r = ax_fn_ax_p_mul(v_toks, ax_add(v_pos, ax_int(1)));
  AxVal v_rhs = ax_bi_texto(ax_bi_lista_obter(v_r, ax_int(1)));
  AxVal v_fname = ax_str("ax_sub");
  if (ax_truthy(ax_eq(v_t, ax_str("+")))) {
  v_fname = ax_str("ax_add");
  }
  AxVal v_nxt = ax_fn_ax_wrap_bin(v_fname, v_acc, v_rhs);
  return ax_fn_ax_p_add_tail(v_toks, ax_bi_inteiro(ax_bi_lista_obter(v_r, ax_int(0))), v_nxt);
  }
  return ax_list_from(2, ax_bi_texto(v_pos), v_acc);
  return ax_unit();
}

static AxVal ax_fn_ax_p_add(AxVal v_toks, AxVal v_pos) {
  AxVal v_r = ax_fn_ax_p_mul(v_toks, v_pos);
  return ax_fn_ax_p_add_tail(v_toks, ax_bi_inteiro(ax_bi_lista_obter(v_r, ax_int(0))), ax_bi_texto(ax_bi_lista_obter(v_r, ax_int(1))));
  return ax_unit();
}

static AxVal ax_fn_ax_p_cmp_tail(AxVal v_toks, AxVal v_pos, AxVal v_acc) {
  AxVal v_t = ax_fn_ax_tok_e(v_toks, v_pos);
  if (ax_truthy(ax_or(ax_or(ax_or(ax_eq(v_t, ax_str("<")), ax_eq(v_t, ax_str(">"))), ax_eq(v_t, ax_str("<="))), ax_eq(v_t, ax_str(">="))))) {
  AxVal v_r = ax_fn_ax_p_add(v_toks, ax_add(v_pos, ax_int(1)));
  AxVal v_rhs = ax_bi_texto(ax_bi_lista_obter(v_r, ax_int(1)));
  AxVal v_fname = ax_str("ax_ge");
  if (ax_truthy(ax_eq(v_t, ax_str("<")))) {
  v_fname = ax_str("ax_lt");
  } else {
  if (ax_truthy(ax_eq(v_t, ax_str(">")))) {
  v_fname = ax_str("ax_gt");
  } else {
  if (ax_truthy(ax_eq(v_t, ax_str("<=")))) {
  v_fname = ax_str("ax_le");
  }
  }
  }
  AxVal v_nxt = ax_fn_ax_wrap_bin(v_fname, v_acc, v_rhs);
  return ax_fn_ax_p_cmp_tail(v_toks, ax_bi_inteiro(ax_bi_lista_obter(v_r, ax_int(0))), v_nxt);
  }
  return ax_list_from(2, ax_bi_texto(v_pos), v_acc);
  return ax_unit();
}

static AxVal ax_fn_ax_p_cmp(AxVal v_toks, AxVal v_pos) {
  AxVal v_r = ax_fn_ax_p_add(v_toks, v_pos);
  return ax_fn_ax_p_cmp_tail(v_toks, ax_bi_inteiro(ax_bi_lista_obter(v_r, ax_int(0))), ax_bi_texto(ax_bi_lista_obter(v_r, ax_int(1))));
  return ax_unit();
}

static AxVal ax_fn_ax_p_eq_tail(AxVal v_toks, AxVal v_pos, AxVal v_acc) {
  AxVal v_t = ax_fn_ax_tok_e(v_toks, v_pos);
  if (ax_truthy(ax_or(ax_eq(v_t, ax_str("==")), ax_eq(v_t, ax_str("!="))))) {
  AxVal v_r = ax_fn_ax_p_cmp(v_toks, ax_add(v_pos, ax_int(1)));
  AxVal v_rhs = ax_bi_texto(ax_bi_lista_obter(v_r, ax_int(1)));
  AxVal v_fname = ax_str("ax_neq");
  if (ax_truthy(ax_eq(v_t, ax_str("==")))) {
  v_fname = ax_str("ax_eq");
  }
  AxVal v_nxt = ax_fn_ax_wrap_bin(v_fname, v_acc, v_rhs);
  return ax_fn_ax_p_eq_tail(v_toks, ax_bi_inteiro(ax_bi_lista_obter(v_r, ax_int(0))), v_nxt);
  }
  return ax_list_from(2, ax_bi_texto(v_pos), v_acc);
  return ax_unit();
}

static AxVal ax_fn_ax_p_eq(AxVal v_toks, AxVal v_pos) {
  AxVal v_r = ax_fn_ax_p_cmp(v_toks, v_pos);
  return ax_fn_ax_p_eq_tail(v_toks, ax_bi_inteiro(ax_bi_lista_obter(v_r, ax_int(0))), ax_bi_texto(ax_bi_lista_obter(v_r, ax_int(1))));
  return ax_unit();
}

static AxVal ax_fn_ax_p_and_tail(AxVal v_toks, AxVal v_pos, AxVal v_acc) {
  if (ax_truthy(ax_eq(ax_fn_ax_tok_e(v_toks, v_pos), ax_str("&&")))) {
  AxVal v_r = ax_fn_ax_p_eq(v_toks, ax_add(v_pos, ax_int(1)));
  AxVal v_rhs = ax_bi_texto(ax_bi_lista_obter(v_r, ax_int(1)));
  AxVal v_nxt = ax_fn_ax_wrap_bin(ax_str("ax_and"), v_acc, v_rhs);
  return ax_fn_ax_p_and_tail(v_toks, ax_bi_inteiro(ax_bi_lista_obter(v_r, ax_int(0))), v_nxt);
  }
  return ax_list_from(2, ax_bi_texto(v_pos), v_acc);
  return ax_unit();
}

static AxVal ax_fn_ax_p_and(AxVal v_toks, AxVal v_pos) {
  AxVal v_r = ax_fn_ax_p_eq(v_toks, v_pos);
  return ax_fn_ax_p_and_tail(v_toks, ax_bi_inteiro(ax_bi_lista_obter(v_r, ax_int(0))), ax_bi_texto(ax_bi_lista_obter(v_r, ax_int(1))));
  return ax_unit();
}

static AxVal ax_fn_ax_p_or_tail(AxVal v_toks, AxVal v_pos, AxVal v_acc) {
  if (ax_truthy(ax_eq(ax_fn_ax_tok_e(v_toks, v_pos), ax_str("||")))) {
  AxVal v_r = ax_fn_ax_p_and(v_toks, ax_add(v_pos, ax_int(1)));
  AxVal v_rhs = ax_bi_texto(ax_bi_lista_obter(v_r, ax_int(1)));
  AxVal v_nxt = ax_fn_ax_wrap_bin(ax_str("ax_or"), v_acc, v_rhs);
  return ax_fn_ax_p_or_tail(v_toks, ax_bi_inteiro(ax_bi_lista_obter(v_r, ax_int(0))), v_nxt);
  }
  return ax_list_from(2, ax_bi_texto(v_pos), v_acc);
  return ax_unit();
}

static AxVal ax_fn_ax_p_or(AxVal v_toks, AxVal v_pos) {
  AxVal v_r = ax_fn_ax_p_and(v_toks, v_pos);
  return ax_fn_ax_p_or_tail(v_toks, ax_bi_inteiro(ax_bi_lista_obter(v_r, ax_int(0))), ax_bi_texto(ax_bi_lista_obter(v_r, ax_int(1))));
  return ax_unit();
}

static AxVal ax_fn_ax_emit_expr(AxVal v_toks, AxVal v_pos) {
  return ax_fn_ax_p_or(v_toks, v_pos);
  return ax_unit();
}

static AxVal ax_fn_ax_parse_stmts(AxVal v_toks, AxVal v_pos, AxVal v_acc) {
  AxVal v_t = ax_fn_ax_tok_e(v_toks, v_pos);
  if (ax_truthy(ax_eq(v_t, ax_str("}")))) {
  return ax_list_from(2, ax_bi_texto(ax_add(v_pos, ax_int(1))), v_acc);
  }
  if (ax_truthy(ax_eq(v_t, ax_str("<EOF>")))) {
  (void)(ax_bi_falhar(ax_str("bloco sem '}' de fechamento")));
  }
  AxVal v_r = ax_fn_ax_parse_stmt(v_toks, v_pos);
  return ax_fn_ax_parse_stmts(v_toks, ax_bi_inteiro(ax_bi_lista_obter(v_r, ax_int(0))), ax_add(v_acc, ax_bi_texto(ax_bi_lista_obter(v_r, ax_int(1)))));
  return ax_unit();
}

static AxVal ax_fn_ax_parse_bloco_r(AxVal v_toks, AxVal v_pos) {
  if (ax_truthy(ax_neq(ax_fn_ax_tok_e(v_toks, v_pos), ax_str("{")))) {
  (void)(ax_bi_falhar(ax_str("esperado '{'")));
  }
  return ax_fn_ax_parse_stmts(v_toks, ax_add(v_pos, ax_int(1)), ax_str(""));
  return ax_unit();
}

static AxVal ax_fn_ax_parse_if_stmt(AxVal v_toks, AxVal v_pos) {
  AxVal v_r = ax_fn_ax_emit_expr(v_toks, ax_add(v_pos, ax_int(1)));
  AxVal v_cond = ax_bi_texto(ax_bi_lista_obter(v_r, ax_int(1)));
  AxVal v_rb = ax_fn_ax_parse_bloco_r(v_toks, ax_bi_inteiro(ax_bi_lista_obter(v_r, ax_int(0))));
  AxVal v_np_then = ax_bi_inteiro(ax_bi_lista_obter(v_rb, ax_int(0)));
  AxVal v_then_code = ax_bi_texto(ax_bi_lista_obter(v_rb, ax_int(1)));
  AxVal v_out = ax_add(ax_add(ax_add(ax_add(ax_str("  if (ax_truthy("), v_cond), ax_str(")) {\n")), v_then_code), ax_str("  }"));
  AxVal v_tnext = ax_fn_ax_tok_e(v_toks, v_np_then);
  if (ax_truthy(ax_or(ax_eq(v_tnext, ax_str("senao")), ax_eq(v_tnext, ax_str("else"))))) {
  v_out = ax_add(v_out, ax_str(" else {\n"));
  AxVal v_nxt = ax_add(v_np_then, ax_int(1));
  AxVal v_t2 = ax_fn_ax_tok_e(v_toks, v_nxt);
  if (ax_truthy(ax_or(ax_eq(v_t2, ax_str("se")), ax_eq(v_t2, ax_str("if"))))) {
  AxVal v_nested = ax_fn_ax_parse_stmt(v_toks, v_nxt);
  v_out = ax_add(ax_add(v_out, ax_bi_texto(ax_bi_lista_obter(v_nested, ax_int(1)))), ax_str("  }\n"));
  return ax_list_from(2, ax_bi_texto(ax_bi_inteiro(ax_bi_lista_obter(v_nested, ax_int(0)))), v_out);
  }
  AxVal v_eb = ax_fn_ax_parse_bloco_r(v_toks, v_nxt);
  v_out = ax_add(ax_add(v_out, ax_bi_texto(ax_bi_lista_obter(v_eb, ax_int(1)))), ax_str("  }\n"));
  return ax_list_from(2, ax_bi_texto(ax_bi_inteiro(ax_bi_lista_obter(v_eb, ax_int(0)))), v_out);
  }
  return ax_list_from(2, ax_bi_texto(v_np_then), ax_add(v_out, ax_str("\n")));
  return ax_unit();
}

static AxVal ax_fn_ax_parse_stmt(AxVal v_toks, AxVal v_pos) {
  AxVal v_t = ax_fn_ax_tok_e(v_toks, v_pos);
  if (ax_truthy(ax_or(ax_or(ax_or(ax_eq(v_t, ax_str("let")), ax_eq(v_t, ax_str("deixe"))), ax_eq(v_t, ax_str("mut"))), ax_eq(v_t, ax_str("var"))))) {
  AxVal v_ri = ax_fn_ax_expect_ident_r(v_toks, ax_add(v_pos, ax_int(1)));
  AxVal v_name = ax_bi_texto(ax_bi_lista_obter(v_ri, ax_int(1)));
  AxVal v_np = ax_bi_inteiro(ax_bi_lista_obter(v_ri, ax_int(0)));
  if (ax_truthy(ax_eq(ax_fn_ax_tok_e(v_toks, v_np), ax_str(":")))) {
  v_np = ax_fn_ax_skip_tipo(v_toks, ax_add(v_np, ax_int(1)));
  }
  v_np = ax_fn_ax_expect(v_toks, v_np, ax_str("="));
  AxVal v_re = ax_fn_ax_emit_expr(v_toks, v_np);
  AxVal v_init = ax_bi_texto(ax_bi_lista_obter(v_re, ax_int(1)));
  AxVal v_fim = ax_fn_ax_expect(v_toks, ax_bi_inteiro(ax_bi_lista_obter(v_re, ax_int(0))), ax_str(";"));
  return ax_list_from(2, ax_bi_texto(v_fim), ax_add(ax_add(ax_add(ax_add(ax_str("  AxVal v_"), v_name), ax_str(" = ")), v_init), ax_str(";\n")));
  }
  if (ax_truthy(ax_or(ax_eq(v_t, ax_str("se")), ax_eq(v_t, ax_str("if"))))) {
  return ax_fn_ax_parse_if_stmt(v_toks, v_pos);
  }
  if (ax_truthy(ax_or(ax_eq(v_t, ax_str("retorne")), ax_eq(v_t, ax_str("return"))))) {
  if (ax_truthy(ax_eq(ax_fn_ax_tok_e(v_toks, ax_add(v_pos, ax_int(1))), ax_str(";")))) {
  return ax_list_from(2, ax_bi_texto(ax_add(v_pos, ax_int(2))), ax_str("  return ax_unit();\n"));
  }
  AxVal v_re = ax_fn_ax_emit_expr(v_toks, ax_add(v_pos, ax_int(1)));
  AxVal v_val = ax_bi_texto(ax_bi_lista_obter(v_re, ax_int(1)));
  AxVal v_fim = ax_fn_ax_expect(v_toks, ax_bi_inteiro(ax_bi_lista_obter(v_re, ax_int(0))), ax_str(";"));
  return ax_list_from(2, ax_bi_texto(v_fim), ax_add(ax_add(ax_str("  return "), v_val), ax_str(";\n")));
  }
  if (ax_truthy(ax_or(ax_eq(v_t, ax_str("para")), ax_eq(v_t, ax_str("for"))))) {
  AxVal v_rv = ax_fn_ax_expect_ident_r(v_toks, ax_add(v_pos, ax_int(1)));
  AxVal v_vname = ax_bi_texto(ax_bi_lista_obter(v_rv, ax_int(1)));
  AxVal v_np = ax_bi_inteiro(ax_bi_lista_obter(v_rv, ax_int(0)));
  AxVal v_kw = ax_fn_ax_tok_e(v_toks, v_np);
  if (ax_truthy(ax_and(ax_neq(v_kw, ax_str("em")), ax_neq(v_kw, ax_str("in"))))) {
  (void)(ax_bi_falhar(ax_str("esperado 'em/in' no loop")));
  }
  AxVal v_re = ax_fn_ax_emit_expr(v_toks, ax_add(v_np, ax_int(1)));
  AxVal v_it = ax_bi_texto(ax_bi_lista_obter(v_re, ax_int(1)));
  AxVal v_rb = ax_fn_ax_parse_bloco_r(v_toks, ax_bi_inteiro(ax_bi_lista_obter(v_re, ax_int(0))));
  AxVal v_body = ax_bi_texto(ax_bi_lista_obter(v_rb, ax_int(1)));
  AxVal v_code = ax_add(ax_add(ax_add(ax_add(ax_add(ax_add(ax_str("  { AxVal __it = "), v_it), ax_str("; for (long long __ix = 0; ax_truthy(ax_lt(ax_int(__ix), ax_int(ax_list_len(__it)))); __ix = __ix + 1) { AxVal v_")), v_vname), ax_str(" = ax_list_get(__it, ax_int(__ix));\n")), v_body), ax_str("  } }\n"));
  return ax_list_from(2, ax_bi_texto(ax_bi_inteiro(ax_bi_lista_obter(v_rb, ax_int(0)))), v_code);
  }
  if (ax_truthy(ax_and(ax_fn_ax_eh_ident_tok(v_t), ax_eq(ax_fn_ax_tok_e(v_toks, ax_add(v_pos, ax_int(1))), ax_str("="))))) {
  AxVal v_name = v_t;
  AxVal v_re = ax_fn_ax_emit_expr(v_toks, ax_add(v_pos, ax_int(2)));
  AxVal v_val = ax_bi_texto(ax_bi_lista_obter(v_re, ax_int(1)));
  AxVal v_fim = ax_fn_ax_expect(v_toks, ax_bi_inteiro(ax_bi_lista_obter(v_re, ax_int(0))), ax_str(";"));
  return ax_list_from(2, ax_bi_texto(v_fim), ax_add(ax_add(ax_add(ax_add(ax_str("  v_"), v_name), ax_str(" = ")), v_val), ax_str(";\n")));
  }
  AxVal v_re = ax_fn_ax_emit_expr(v_toks, v_pos);
  AxVal v_expr = ax_bi_texto(ax_bi_lista_obter(v_re, ax_int(1)));
  AxVal v_fim = ax_fn_ax_expect(v_toks, ax_bi_inteiro(ax_bi_lista_obter(v_re, ax_int(0))), ax_str(";"));
  return ax_list_from(2, ax_bi_texto(v_fim), ax_add(ax_add(ax_str("  (void)("), v_expr), ax_str(");\n")));
  return ax_unit();
}

static AxVal ax_fn_ax_parse_anotacoes(AxVal v_toks, AxVal v_pos, AxVal v_mz) {
  if (ax_truthy(ax_eq(ax_fn_ax_tok_e(v_toks, v_pos), ax_str("@")))) {
  AxVal v_ann = ax_fn_ax_tok_e(v_toks, ax_add(v_pos, ax_int(1)));
  if (ax_truthy(ax_not(ax_fn_ax_anotacao_valida(v_ann)))) {
  (void)(ax_bi_falhar(ax_str("anotacao desconhecida")));
  }
  return ax_fn_ax_parse_anotacoes(v_toks, ax_add(v_pos, ax_int(2)), ax_or(v_mz, ax_eq(v_ann, ax_str("mul_zero"))));
  }
  AxVal v_flag = ax_str("0");
  if (ax_truthy(v_mz)) {
  v_flag = ax_str("1");
  }
  return ax_list_from(2, ax_bi_texto(v_pos), v_flag);
  return ax_unit();
}

static AxVal ax_fn_ax_parse_param_loop(AxVal v_toks, AxVal v_pos, AxVal v_acc, AxVal v_count) {
  AxVal v_ri = ax_fn_ax_expect_ident_r(v_toks, v_pos);
  AxVal v_pn = ax_bi_texto(ax_bi_lista_obter(v_ri, ax_int(1)));
  AxVal v_np = ax_bi_inteiro(ax_bi_lista_obter(v_ri, ax_int(0)));
  v_np = ax_fn_ax_expect(v_toks, v_np, ax_str(":"));
  v_np = ax_fn_ax_skip_tipo(v_toks, v_np);
  AxVal v_frag = ax_add(ax_str("AxVal v_"), v_pn);
  AxVal v_acc2 = v_frag;
  if (ax_truthy(ax_gt(v_count, ax_int(0)))) {
  v_acc2 = ax_add(ax_add(v_acc, ax_str(", ")), v_frag);
  }
  AxVal v_t = ax_fn_ax_tok_e(v_toks, v_np);
  if (ax_truthy(ax_eq(v_t, ax_str(",")))) {
  return ax_fn_ax_parse_param_loop(v_toks, ax_add(v_np, ax_int(1)), v_acc2, ax_add(v_count, ax_int(1)));
  }
  if (ax_truthy(ax_eq(v_t, ax_str(")")))) {
  return ax_list_from(2, ax_bi_texto(ax_add(v_np, ax_int(1))), v_acc2);
  }
  (void)(ax_bi_falhar(ax_str("esperado ',' ou ')' nos parametros")));
  return ax_list_from(2, ax_bi_texto(v_np), v_acc2);
  return ax_unit();
}

static AxVal ax_fn_ax_parse_params(AxVal v_toks, AxVal v_pos) {
  if (ax_truthy(ax_eq(ax_fn_ax_tok_e(v_toks, v_pos), ax_str(")")))) {
  return ax_list_from(2, ax_bi_texto(ax_add(v_pos, ax_int(1))), ax_str(""));
  }
  return ax_fn_ax_parse_param_loop(v_toks, v_pos, ax_str(""), ax_int(0));
  return ax_unit();
}

static AxVal ax_fn_ax_parse_fn(AxVal v_toks, AxVal v_pos, AxVal v_mz) {
  AxVal v_ri = ax_fn_ax_expect_ident_r(v_toks, ax_add(v_pos, ax_int(1)));
  AxVal v_name = ax_bi_texto(ax_bi_lista_obter(v_ri, ax_int(1)));
  AxVal v_np = ax_bi_inteiro(ax_bi_lista_obter(v_ri, ax_int(0)));
  v_np = ax_fn_ax_expect(v_toks, v_np, ax_str("("));
  AxVal v_rp = ax_fn_ax_parse_params(v_toks, v_np);
  AxVal v_np2 = ax_bi_inteiro(ax_bi_lista_obter(v_rp, ax_int(0)));
  AxVal v_params = ax_bi_texto(ax_bi_lista_obter(v_rp, ax_int(1)));
  if (ax_truthy(ax_eq(v_params, ax_str("")))) {
  v_params = ax_str("void");
  }
  if (ax_truthy(ax_eq(ax_fn_ax_tok_e(v_toks, v_np2), ax_str("->")))) {
  v_np2 = ax_fn_ax_skip_tipo(v_toks, ax_add(v_np2, ax_int(1)));
  }
  if (ax_truthy(ax_neq(ax_fn_ax_tok_e(v_toks, v_np2), ax_str("{")))) {
  (void)(ax_bi_falhar(ax_str("esperado '{' no corpo da funcao")));
  }
  if (ax_truthy(v_mz)) {
  (void)(ax_fn_ax_verificar_mul_zero(v_toks, v_np2));
  }
  AxVal v_rb = ax_fn_ax_parse_bloco_r(v_toks, v_np2);
  AxVal v_body = ax_bi_texto(ax_bi_lista_obter(v_rb, ax_int(1)));
  AxVal v_proto = ax_add(ax_add(ax_add(ax_add(ax_str("static AxVal ax_fn_"), v_name), ax_str("(")), v_params), ax_str(");"));
  AxVal v_defn = ax_add(ax_add(ax_add(ax_add(ax_add(ax_add(ax_str("static AxVal ax_fn_"), v_name), ax_str("(")), v_params), ax_str(") {\n")), v_body), ax_str("  return ax_unit();\n}"));
  return ax_list_from(4, ax_bi_texto(ax_bi_inteiro(ax_bi_lista_obter(v_rb, ax_int(0)))), v_proto, v_defn, v_name);
  return ax_unit();
}

static AxVal ax_fn_ax_parse_top(AxVal v_toks, AxVal v_pos, AxVal v_protos, AxVal v_defs, AxVal v_nomes, AxVal v_hash) {
  AxVal v_t = ax_fn_ax_tok_e(v_toks, v_pos);
  if (ax_truthy(ax_eq(v_t, ax_str("<EOF>")))) {
  return ax_fn_ax_montar_programa(v_protos, v_defs, v_nomes, v_hash);
  }
  if (ax_truthy(ax_or(ax_eq(v_t, ax_str("importar")), ax_eq(v_t, ax_str("import"))))) {
  AxVal v_np = ax_fn_ax_pular_ate(v_toks, v_pos, ax_str(";"));
  return ax_fn_ax_parse_top(v_toks, ax_add(v_np, ax_int(1)), v_protos, v_defs, v_nomes, v_hash);
  }
  if (ax_truthy(ax_eq(v_t, ax_str("const")))) {
  (void)(ax_bi_falhar(ax_str("const nao suportado no nucleo nativo")));
  }
  AxVal v_ra = ax_fn_ax_parse_anotacoes(v_toks, v_pos, ax_bool(0));
  AxVal v_np = ax_bi_inteiro(ax_bi_lista_obter(v_ra, ax_int(0)));
  AxVal v_mz = ax_eq(ax_bi_texto(ax_bi_lista_obter(v_ra, ax_int(1))), ax_str("1"));
  AxVal v_t2 = ax_fn_ax_tok_e(v_toks, v_np);
  if (ax_truthy(ax_or(ax_or(ax_eq(v_t2, ax_str("fn")), ax_eq(v_t2, ax_str("operador"))), ax_eq(v_t2, ax_str("operator"))))) {
  AxVal v_rf = ax_fn_ax_parse_fn(v_toks, v_np, v_mz);
  AxVal v__p = ax_bi_lista_adicionar(v_protos, ax_bi_texto(ax_bi_lista_obter(v_rf, ax_int(1))));
  AxVal v__d = ax_bi_lista_adicionar(v_defs, ax_bi_texto(ax_bi_lista_obter(v_rf, ax_int(2))));
  AxVal v__n = ax_bi_lista_adicionar(v_nomes, ax_bi_texto(ax_bi_lista_obter(v_rf, ax_int(3))));
  return ax_fn_ax_parse_top(v_toks, ax_bi_inteiro(ax_bi_lista_obter(v_rf, ax_int(0))), v_protos, v_defs, v_nomes, v_hash);
  }
  (void)(ax_bi_falhar(ax_str("esperado declaracao fn no nivel de topo")));
  return ax_str("");
  return ax_unit();
}

static AxVal ax_fn_ax_parse_programa(AxVal v_toks, AxVal v_hash) {
  return ax_fn_ax_parse_top(v_toks, ax_int(0), ax_list_new(), ax_list_new(), ax_list_new(), v_hash);
  return ax_unit();
}

static AxVal ax_fn_ax_anotacao_valida(AxVal v_n) {
  if (ax_truthy(ax_eq(v_n, ax_str("cirurgico")))) {
  return ax_bool(1);
  }
  if (ax_truthy(ax_eq(v_n, ax_str("uma_gpu")))) {
  return ax_bool(1);
  }
  if (ax_truthy(ax_eq(v_n, ax_str("persistente")))) {
  return ax_bool(1);
  }
  if (ax_truthy(ax_eq(v_n, ax_str("reversivel")))) {
  return ax_bool(1);
  }
  if (ax_truthy(ax_eq(v_n, ax_str("excelencia")))) {
  return ax_bool(1);
  }
  if (ax_truthy(ax_eq(v_n, ax_str("mul_zero")))) {
  return ax_bool(1);
  }
  if (ax_truthy(ax_eq(v_n, ax_str("orcamento")))) {
  return ax_bool(1);
  }
  return ax_bool(0);
  return ax_unit();
}

static AxVal ax_fn_ax_eh_builtin_simples(AxVal v_n) {
  if (ax_truthy(ax_eq(v_n, ax_str("tamanho_texto")))) {
  return ax_bool(1);
  }
  if (ax_truthy(ax_eq(v_n, ax_str("subtexto")))) {
  return ax_bool(1);
  }
  if (ax_truthy(ax_eq(v_n, ax_str("substituir")))) {
  return ax_bool(1);
  }
  if (ax_truthy(ax_eq(v_n, ax_str("dividir")))) {
  return ax_bool(1);
  }
  if (ax_truthy(ax_eq(v_n, ax_str("minusculo")))) {
  return ax_bool(1);
  }
  if (ax_truthy(ax_eq(v_n, ax_str("indice_de")))) {
  return ax_bool(1);
  }
  if (ax_truthy(ax_eq(v_n, ax_str("termina_com")))) {
  return ax_bool(1);
  }
  if (ax_truthy(ax_eq(v_n, ax_str("comeca_com")))) {
  return ax_bool(1);
  }
  if (ax_truthy(ax_eq(v_n, ax_str("contem_literal")))) {
  return ax_bool(1);
  }
  if (ax_truthy(ax_eq(v_n, ax_str("contem")))) {
  return ax_bool(1);
  }
  if (ax_truthy(ax_eq(v_n, ax_str("nao_contem")))) {
  return ax_bool(1);
  }
  if (ax_truthy(ax_eq(v_n, ax_str("texto")))) {
  return ax_bool(1);
  }
  if (ax_truthy(ax_eq(v_n, ax_str("inteiro")))) {
  return ax_bool(1);
  }
  if (ax_truthy(ax_eq(v_n, ax_str("lista_obter")))) {
  return ax_bool(1);
  }
  if (ax_truthy(ax_eq(v_n, ax_str("lista_tamanho")))) {
  return ax_bool(1);
  }
  if (ax_truthy(ax_eq(v_n, ax_str("lista_adicionar")))) {
  return ax_bool(1);
  }
  if (ax_truthy(ax_eq(v_n, ax_str("intervalo")))) {
  return ax_bool(1);
  }
  if (ax_truthy(ax_eq(v_n, ax_str("codigo_caractere")))) {
  return ax_bool(1);
  }
  if (ax_truthy(ax_eq(v_n, ax_str("caractere_codigo")))) {
  return ax_bool(1);
  }
  if (ax_truthy(ax_eq(v_n, ax_str("blake3_texto")))) {
  return ax_bool(1);
  }
  if (ax_truthy(ax_eq(v_n, ax_str("falhar")))) {
  return ax_bool(1);
  }
  if (ax_truthy(ax_eq(v_n, ax_str("argumentos")))) {
  return ax_bool(1);
  }
  if (ax_truthy(ax_eq(v_n, ax_str("json_escapar")))) {
  return ax_bool(1);
  }
  if (ax_truthy(ax_eq(v_n, ax_str("json_obj")))) {
  return ax_bool(1);
  }
  return ax_bool(0);
  return ax_unit();
}

static AxVal ax_fn_ax_eh_builtin_sistema(AxVal v_n) {
  if (ax_truthy(ax_eq(v_n, ax_str("ler_texto")))) {
  return ax_bool(1);
  }
  if (ax_truthy(ax_eq(v_n, ax_str("salvar_dados")))) {
  return ax_bool(1);
  }
  if (ax_truthy(ax_eq(v_n, ax_str("criar_diretorio")))) {
  return ax_bool(1);
  }
  if (ax_truthy(ax_eq(v_n, ax_str("arquivo_existe")))) {
  return ax_bool(1);
  }
  return ax_bool(0);
  return ax_unit();
}

static AxVal ax_fn_ax_tipo_base_valido(AxVal v_b) {
  if (ax_truthy(ax_eq(v_b, ax_str("Inteiro")))) {
  return ax_bool(1);
  }
  if (ax_truthy(ax_eq(v_b, ax_str("Texto")))) {
  return ax_bool(1);
  }
  if (ax_truthy(ax_eq(v_b, ax_str("Booleano")))) {
  return ax_bool(1);
  }
  if (ax_truthy(ax_eq(v_b, ax_str("Real")))) {
  return ax_bool(1);
  }
  if (ax_truthy(ax_eq(v_b, ax_str("Unit")))) {
  return ax_bool(1);
  }
  if (ax_truthy(ax_eq(v_b, ax_str("Lista")))) {
  return ax_bool(1);
  }
  if (ax_truthy(ax_eq(v_b, ax_str("Registro")))) {
  return ax_bool(1);
  }
  if (ax_truthy(ax_eq(v_b, ax_str("Segredo")))) {
  return ax_bool(1);
  }
  if (ax_truthy(ax_eq(v_b, ax_str("NaoConfiavel")))) {
  return ax_bool(1);
  }
  if (ax_truthy(ax_eq(v_b, ax_str("Unico")))) {
  return ax_bool(1);
  }
  if (ax_truthy(ax_eq(v_b, ax_str("Lente")))) {
  return ax_bool(1);
  }
  if (ax_truthy(ax_eq(v_b, ax_str("Caixa")))) {
  return ax_bool(1);
  }
  if (ax_truthy(ax_eq(v_b, ax_str("Json")))) {
  return ax_bool(1);
  }
  if (ax_truthy(ax_eq(v_b, ax_str("Natural")))) {
  return ax_bool(1);
  }
  if (ax_truthy(ax_eq(v_b, ax_str("ProvaPortao")))) {
  return ax_bool(1);
  }
  return ax_bool(0);
  return ax_unit();
}

static AxVal ax_fn_ax_verificar_mul_zero(AxVal v_toks, AxVal v_inicio) {
  AxVal v_n = ax_bi_lista_tamanho(v_toks);
  AxVal v_depth = ax_int(0);
  AxVal v_ativo = ax_bool(1);
  { AxVal __it = ax_bi_intervalo(ax_int(0), v_n); for (long long __ix = 0; ax_truthy(ax_lt(ax_int(__ix), ax_int(ax_list_len(__it)))); __ix = __ix + 1) { AxVal v_i = ax_list_get(__it, ax_int(__ix));
  if (ax_truthy(ax_and(v_ativo, ax_ge(v_i, v_inicio)))) {
  AxVal v_t = ax_bi_texto(ax_bi_lista_obter(v_toks, v_i));
  if (ax_truthy(ax_eq(v_t, ax_str("{")))) {
  v_depth = ax_add(v_depth, ax_int(1));
  } else {
  if (ax_truthy(ax_eq(v_t, ax_str("}")))) {
  v_depth = ax_sub(v_depth, ax_int(1));
  if (ax_truthy(ax_le(v_depth, ax_int(0)))) {
  v_ativo = ax_bool(0);
  }
  } else {
  if (ax_truthy(ax_and(ax_eq(v_t, ax_str("*")), ax_gt(v_depth, ax_int(0))))) {
  (void)(ax_bi_falhar(ax_str("@mul_zero violado: operador '*' presente no corpo")));
  }
  }
  }
  }
  } }
  return ax_unit();
  return ax_unit();
}

static AxVal ax_fn_ax_tipo_risco(AxVal v_t) {
  if (ax_truthy(ax_eq(v_t, ax_str("Segredo")))) {
  return ax_str("Segredo");
  }
  if (ax_truthy(ax_eq(v_t, ax_str("NaoConfiavel")))) {
  return ax_str("NaoConfiavel");
  }
  if (ax_truthy(ax_eq(v_t, ax_str("Unico")))) {
  return ax_str("Unico");
  }
  return ax_str("");
  return ax_unit();
}

static AxVal ax_fn_ax_coletar_riscos(AxVal v_toks) {
  AxVal v_n = ax_bi_lista_tamanho(v_toks);
  AxVal v_out = ax_list_new();
  { AxVal __it = ax_bi_intervalo(ax_int(0), v_n); for (long long __ix = 0; ax_truthy(ax_lt(ax_int(__ix), ax_int(ax_list_len(__it)))); __ix = __ix + 1) { AxVal v_i = ax_list_get(__it, ax_int(__ix));
  if (ax_truthy(ax_lt(ax_add(v_i, ax_int(2)), v_n))) {
  AxVal v_a = ax_bi_texto(ax_bi_lista_obter(v_toks, v_i));
  AxVal v_b = ax_bi_texto(ax_bi_lista_obter(v_toks, ax_add(v_i, ax_int(1))));
  AxVal v_c = ax_bi_texto(ax_bi_lista_obter(v_toks, ax_add(v_i, ax_int(2))));
  if (ax_truthy(ax_and(ax_and(ax_eq(v_b, ax_str(":")), ax_gt(ax_bi_tamanho_texto(v_c), ax_int(0))), ax_neq(ax_fn_ax_tipo_risco(v_c), ax_str(""))))) {
  v_out = ax_add(v_out, ax_list_from(1, ax_add(ax_add(v_c, ax_str(":")), v_a)));
  }
  }
  } }
  return v_out;
  return ax_unit();
}

static AxVal ax_fn_ax_contar_token(AxVal v_toks, AxVal v_alvo) {
  AxVal v_n = ax_bi_lista_tamanho(v_toks);
  AxVal v_c = ax_int(0);
  { AxVal __it = ax_bi_intervalo(ax_int(0), v_n); for (long long __ix = 0; ax_truthy(ax_lt(ax_int(__ix), ax_int(ax_list_len(__it)))); __ix = __ix + 1) { AxVal v_i = ax_list_get(__it, ax_int(__ix));
  if (ax_truthy(ax_eq(ax_bi_texto(ax_bi_lista_obter(v_toks, v_i)), v_alvo))) {
  v_c = ax_add(v_c, ax_int(1));
  }
  } }
  return v_c;
  return ax_unit();
}

static AxVal ax_fn_ax_tem_token(AxVal v_toks, AxVal v_alvo) {
  return ax_gt(ax_fn_ax_contar_token(v_toks, v_alvo), ax_int(0));
  return ax_unit();
}

static AxVal ax_fn_ax_span_contem(AxVal v_toks, AxVal v_ini, AxVal v_fim, AxVal v_alvo) {
  AxVal v_achou = ax_bool(0);
  { AxVal __it = ax_bi_intervalo(ax_int(0), ax_bi_lista_tamanho(v_toks)); for (long long __ix = 0; ax_truthy(ax_lt(ax_int(__ix), ax_int(ax_list_len(__it)))); __ix = __ix + 1) { AxVal v_i = ax_list_get(__it, ax_int(__ix));
  if (ax_truthy(ax_and(ax_and(ax_and(ax_ge(v_i, v_ini), ax_le(v_i, v_fim)), ax_lt(v_i, ax_bi_lista_tamanho(v_toks))), ax_eq(ax_bi_texto(ax_bi_lista_obter(v_toks, v_i)), v_alvo)))) {
  v_achou = ax_bool(1);
  }
  } }
  return v_achou;
  return ax_unit();
}

static AxVal ax_fn_ax_fim_ate_ponto_e_virgula(AxVal v_toks, AxVal v_pos) {
  AxVal v_n = ax_bi_lista_tamanho(v_toks);
  AxVal v_fim = ax_sub(v_n, ax_int(1));
  AxVal v_achou = ax_bool(0);
  { AxVal __it = ax_bi_intervalo(ax_int(0), v_n); for (long long __ix = 0; ax_truthy(ax_lt(ax_int(__ix), ax_int(ax_list_len(__it)))); __ix = __ix + 1) { AxVal v_i = ax_list_get(__it, ax_int(__ix));
  if (ax_truthy(ax_and(ax_and(ax_and(ax_not(v_achou), ax_ge(v_i, v_pos)), ax_lt(v_i, v_n)), ax_eq(ax_bi_texto(ax_bi_lista_obter(v_toks, v_i)), ax_str(";"))))) {
  v_fim = v_i;
  v_achou = ax_bool(1);
  }
  } }
  return v_fim;
  return ax_unit();
}

static AxVal ax_fn_ax_eh_tipo_confiavel(AxVal v_t) {
  return ax_or(ax_or(ax_or(ax_or(ax_eq(v_t, ax_str("Texto")), ax_eq(v_t, ax_str("Inteiro"))), ax_eq(v_t, ax_str("Booleano"))), ax_eq(v_t, ax_str("Lista"))), ax_eq(v_t, ax_str("Registro")));
  return ax_unit();
}

static AxVal ax_fn_ax_verificar_proveniencia(AxVal v_toks) {
  AxVal v_riscos = ax_fn_ax_coletar_riscos(v_toks);
  AxVal v_n = ax_bi_lista_tamanho(v_toks);
  { AxVal __it = ax_bi_intervalo(ax_int(0), ax_bi_lista_tamanho(v_riscos)); for (long long __ix = 0; ax_truthy(ax_lt(ax_int(__ix), ax_int(ax_list_len(__it)))); __ix = __ix + 1) { AxVal v_i = ax_list_get(__it, ax_int(__ix));
  AxVal v_item = ax_bi_texto(ax_bi_lista_obter(v_riscos, v_i));
  AxVal v_sep = ax_bi_indice_de(v_item, ax_str(":"));
  AxVal v_kind = ax_bi_subtexto(v_item, ax_int(0), v_sep);
  AxVal v_nome = ax_bi_subtexto(v_item, ax_add(v_sep, ax_int(1)), ax_bi_tamanho_texto(v_item));
  AxVal v_usos = ax_fn_ax_contar_token(v_toks, v_nome);
  if (ax_truthy(ax_and(ax_eq(v_kind, ax_str("Unico")), ax_gt(v_usos, ax_int(2))))) {
  (void)(ax_bi_falhar(ax_str("variavel Unico usada mais de uma vez")));
  }
  if (ax_truthy(ax_and(ax_eq(v_kind, ax_str("Segredo")), ax_or(ax_fn_ax_tem_token(v_toks, ax_str("imprimir")), ax_fn_ax_tem_token(v_toks, ax_str("print")))))) {
  (void)(ax_bi_falhar(ax_str("vazamento de Segredo em impressao")));
  }
  if (ax_truthy(ax_or(ax_or(ax_eq(v_kind, ax_str("NaoConfiavel")), ax_eq(v_kind, ax_str("Segredo"))), ax_eq(v_kind, ax_str("Unico"))))) {
  { AxVal __it = ax_bi_intervalo(ax_int(0), v_n); for (long long __ix = 0; ax_truthy(ax_lt(ax_int(__ix), ax_int(ax_list_len(__it)))); __ix = __ix + 1) { AxVal v_j = ax_list_get(__it, ax_int(__ix));
  if (ax_truthy(ax_lt(ax_add(v_j, ax_int(4)), v_n))) {
  AxVal v_t0 = ax_bi_texto(ax_bi_lista_obter(v_toks, v_j));
  AxVal v_t2 = ax_bi_texto(ax_bi_lista_obter(v_toks, ax_add(v_j, ax_int(2))));
  AxVal v_t3 = ax_bi_texto(ax_bi_lista_obter(v_toks, ax_add(v_j, ax_int(3))));
  if (ax_truthy(ax_and(ax_and(ax_or(ax_or(ax_or(ax_eq(v_t0, ax_str("let")), ax_eq(v_t0, ax_str("mut"))), ax_eq(v_t0, ax_str("deixe"))), ax_eq(v_t0, ax_str("var"))), ax_eq(v_t2, ax_str(":"))), ax_fn_ax_eh_tipo_confiavel(v_t3)))) {
  AxVal v_fim = ax_fn_ax_fim_ate_ponto_e_virgula(v_toks, v_j);
  if (ax_truthy(ax_fn_ax_span_contem(v_toks, v_j, v_fim, v_nome))) {
  (void)(ax_bi_falhar(ax_str("atribuicao insegura de dado sensivel para tipo confiavel")));
  }
  }
  }
  } }
  }
  } }
  return ax_unit();
  return ax_unit();
}

int main(int argc, char **argv) {
  ax_set_args(argc, argv);
  AxVal __ret = ax_fn_principais();
  ax_emit_result(__ret);
  return 0;
}
