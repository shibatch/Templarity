#ifndef TEMPLARITY_SRC_WORKER_H_INCLUDED
#define TEMPLARITY_SRC_WORKER_H_INCLUDED

#include "request.h"

#include <templarity/templarity.h>

#include <cstdint>
#include <memory>
#include <string>
#include <vector>

namespace templarity::core {

struct WorkerObservation {
  templarity_fallback_state state = TEMPLARITY_FALLBACK_STATE_UNKNOWN;
  std::uint64_t generation = 0;
  std::string session_identity;
  std::string protocol_identity;
  std::string implementation_identity;
  std::string reference_environment_identity;
  std::string diagnostic;
};

struct WorkerRenderResult {
  std::string result_json;
};

class WorkerSession {
public:
  WorkerSession(templarity_worker_discovery discovery, std::string executable,
                templarity_limits_v1 limits);
  ~WorkerSession();
  WorkerSession(const WorkerSession &) = delete;
  WorkerSession &operator=(const WorkerSession &) = delete;

  Status probe(const RequirementsFacts &requirements, WorkerObservation &observation) noexcept;
  Status get(const RequirementsFacts &requirements, WorkerObservation &observation) const noexcept;
  Status render(const ValidatedRequest &request, templarity_fallback_policy policy,
                WorkerRenderResult &result, WorkerObservation &observation) noexcept;
  Status invalidate(const RequirementsFacts &requirements, WorkerObservation &observation) noexcept;
  Status shutdown() noexcept;

private:
  struct Impl;
  std::unique_ptr<Impl> impl_;
};

} // namespace templarity::core

#endif
