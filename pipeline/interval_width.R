# Source pipeline/interval_join.R and pipeline/roster.R first. Use exactly
# the reviewed 4,500-draw models and summarize their disclosed recipients.
# Simulated and published endpoints are rounded to the published precision
# before subtraction so width totals and absolute misses use integer tenths.
measure_width <- function(estimate, target) {
  observed <- round(10 * (target$upper - target$lower))
  rounded <- round(1000 * round(estimate, 3))
  modeled <- rounded[, 2] - rounded[, 1]
  stopifnot(length(observed) == length(modeled), all(observed > 0), all(modeled > 0))
  c(observed_tenths = sum(observed), width_tenths = sum(modeled),
    absolute_tenths = sum(abs(modeled - observed)),
    below = sum(modeled < observed), above = sum(modeled > observed))
}

compare_widths <- function(directory, measure) {
  path <- function(date) file.path(directory, paste0(measure, date, ".csv"))
  training <- read.csv(path("2026-05-13"))
  target <- read.csv(path("2026-08-13"))
  earlier <- simulate_bounds(target[c("cases", "score")], predict_sd(training, target))$earlier
  baseline <- c(evaluate(earlier, target), measure_width(earlier, target))
  rm(earlier)

  # The mixed simulation sends each scenario's bounds straight to evaluate().
  # Observe that call inside a local copy, without altering either model or
  # retaining hospital-level predictions. Keep the same default seeds.
  summaries <- list()
  score <- evaluate
  evaluate <- function(estimate, target) {
    summaries[[length(summaries) + 1L]] <<- measure_width(estimate, target)
    score(estimate, target)
  }
  replay <- simulate_roster
  environment(replay) <- environment()
  mask <- scan(file.path(directory, paste0(measure, "2026-08-13.mask")), quiet = TRUE)
  stopifnot(all(mask[-1] %in% 0:1))
  metrics <- replay(training, target, as.logical(mask[-1]), mask[1] / 100)
  stopifnot(rownames(metrics)[1] == "mixed", length(summaries) == nrow(metrics))
  rbind(earlier = baseline, mixed = c(metrics["mixed", ], summaries[[1]]))
}

write_widths <- function(directory, measure) {
  out <- file.path(directory, paste0(measure, "2026-08-13.width.out"))
  write.csv(compare_widths(directory, measure), out)
}
