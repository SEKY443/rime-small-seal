/*
 * Feed key sequences to librime and print what the menu offers.
 * Build and run through scripts/probe.sh.
 *
 *   rime_probe USER_DIR SHARED_DIR STAGING_DIR SCHEMA_ID [-o option=0|1]... KEYS...
 *
 * KEYS use librime's key sequence syntax, e.g. "zhongguo" or "{Shift+1}".
 * Each KEYS argument runs in a fresh composition; the output is one block per
 * argument: preedit, then "index text [comment]" for the first page, then
 * the text that a Return key would commit.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <rime_api.h>

int main(int argc, char** argv) {
  if (argc < 6) {
    fprintf(stderr, "usage: %s USER SHARED STAGING SCHEMA [-o opt=0|1]... KEYS...\n", argv[0]);
    return 2;
  }
  RIME_STRUCT(RimeTraits, traits);
  traits.user_data_dir = argv[1];
  traits.shared_data_dir = argv[2];
  traits.staging_dir = argv[3];
  traits.app_name = "rime.probe";
  traits.distribution_name = "probe";
  traits.min_log_level = 2;
  traits.log_dir = "/dev/null";
  RimeApi* rime = rime_get_api();
  rime->setup(&traits);
  rime->initialize(&traits);
  RimeSessionId session = rime->create_session();
  if (!session || !rime->select_schema(session, argv[4])) {
    fprintf(stderr, "cannot select schema %s\n", argv[4]);
    return 1;
  }
  int status = 0;
  for (int i = 5; i < argc; i++) {
    if (strcmp(argv[i], "-o") == 0 && i + 1 < argc) {
      char* eq = strchr(argv[++i], '=');
      if (eq) {
        *eq = 0;
        rime->set_option(session, argv[i], eq[1] == '1');
      }
      continue;
    }
    rime->clear_composition(session);
    if (!rime->simulate_key_sequence(session, argv[i])) {
      printf("== %s\n  (key sequence rejected)\n", argv[i]);
      status = 1;
      continue;
    }
    printf("== %s\n", argv[i]);
    RIME_STRUCT(RimeContext, ctx);
    if (rime->get_context(session, &ctx)) {
      printf("  preedit: %s\n", ctx.composition.preedit ? ctx.composition.preedit : "");
      for (int k = 0; k < ctx.menu.num_candidates; k++) {
        RimeCandidate* c = &ctx.menu.candidates[k];
        printf("  %d %s%s%s\n", k + 1, c->text, c->comment ? "  " : "", c->comment ? c->comment : "");
      }
      if (ctx.commit_text_preview) printf("  commit: %s\n", ctx.commit_text_preview);
      rime->free_context(&ctx);
    }
    RIME_STRUCT(RimeCommit, commit);
    if (rime->commit_composition(session) && rime->get_commit(session, &commit)) {
      printf("  committed: %s\n", commit.text);
      rime->free_commit(&commit);
    }
  }
  rime->destroy_session(session);
  rime->finalize();
  return status;
}
