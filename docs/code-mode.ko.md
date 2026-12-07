[English](code-mode.md) | **Korean**

# 코드 모드 (토큰 최적화)

등록된 MCP 도구는 세션을 시작할 때마다 스키마가 모델 컨텍스트에 들어갑니다.
읽기와 변경 도구가 약 80개이면 작업을 시작하기도 전에 약 18,000 토큰이 쓰이고,
필요한 필드가 두 개뿐이어도 모든 결과가 전체로 반환됩니다.

코드 모드는 대신 도구 두 개(스키마 약 400 토큰)를 등록합니다.

| 도구 | 용도 |
| --- | --- |
| `openstack_search_functions` | 호출할 수 있는 함수를 찾음. 키워드는 일치하는 이름과 시그니처를, 정확한 이름은 전체 문서를, 빈 질의는 모든 이름을 반환 |
| `openstack_execute` | 읽기 전용 도구가 모두 미리 정의된 함수인 짧은 Python을 실행. 코드가 걸러내고 집계한 뒤 답만 `print()`하거나 `result`에 설정 |

```python
# what the agent sends to openstack_execute
ports = get_network_ports(all_projects=True, limit=100)["ports"]
show(count_by(ports, "project_name"))
show(pick([p for p in ports if p["status"] != "ACTIVE"], "id", "status"))
```

모든 포트가 아니라 출력된 결과만 돌아옵니다.

## 켜는 방법

서버 환경에 `MCP_TOOL_MODE=code`를 설정하고(Claude Code는
`claude mcp add -e MCP_TOOL_MODE=code ...`, Claude Desktop은 서버의 `env` 블록)
클라이언트를 다시 시작합니다. 값은 서버 시작 시 읽습니다. `full`(기본값)은 기존
도구를 등록하고 코드 도구는 등록하지 않습니다.

코드 모드는 읽기 전용입니다. 리소스도 변경하려면 `ALLOW_MODIFY_OPERATIONS=true`인
서버 항목을 `full` 모드로 하나 더 등록하세요.

## 코드에서 호출할 수 있는 것

- 읽기 전용 힌트가 있는 등록된 모든 도구, 즉 모든 `get_*`, `search_*` 도구와
  `CAPI_KUBECONFIG`를 설정한 경우의 `get_capi_*`. 도구와 같은 인자를 키워드나
  도구의 파라미터 순서로 받고, 도구가 반환한 JSON을 파싱해 돌려줍니다. 페이징도
  평소처럼 `limit`과 `marker`로 동작합니다.
- 실패한 호출은 도구의 오류 문구와 함께 예외를 발생시킵니다. 실패가 예상되면
  `try`/`except`로 감싸세요.
- 헬퍼: `pick(rows, *fields)`, `count_by(rows, key)`, `get(obj, "a.b.0")`,
  `show(x)`. 미리 로드됨: `json`, `re`, `math`, `statistics`, `itertools`,
  `Counter`, `defaultdict`, `datetime`, `timedelta`, `timezone`.
- 사용할 수 없음: import, 파일, 네트워크, 클래스, `with`, `match`, `eval`, `exec`,
  `getattr` 류 내장 함수, `_`로 시작하는 이름과 속성.

## 설정

| 변수 | 의미 | 기본값 |
| --- | --- | --- |
| `MCP_TOOL_MODE` | `full` 또는 `code` | `full` |
| `MCP_CODE_TIMEOUT` | 한 번 실행이 도구 호출을 포함해 걸릴 수 있는 시간(초) | `60` |
| `MCP_CODE_MAX_CALLS` | 한 번 실행이 호출할 수 있는 도구 횟수 | `200` |
| `MCP_CODE_MAX_OUTPUT` | 반환하는 출력 또는 결과의 글자 수 | `8000` |
| `MCP_CODE_MEMORY_MB` | 샌드박스 프로세스의 메모리 제한(POSIX) | `512` |

모든 숫자는 양의 정수입니다. 잘못된 `MCP_TOOL_MODE`는 서버 시작을 중단시키고,
잘못된 숫자는 그 값을 읽는 실행을 실패시킵니다.

## 안전 모델

- **구조적으로 읽기 전용.** 읽기 전용 힌트가 있는 도구만 호출할 수 있습니다.
  `ALLOW_MODIFY_OPERATIONS` 값과 관계없이 `set_*` 도구는 노출되지 않습니다.
- **샌드박스에 자격 증명 없음.** 코드는 빈 환경과 site-packages 없이 별도의
  Python 프로세스에서 실행됩니다. 자격 증명도 OpenStack 연결도 없으며, 서버에
  허용된 도구를 호출해 달라고 요청만 할 수 있습니다. 각 호출은 호출자 자신의
  요청 안에서 실행되므로 [멀티 유저 모드](multi-user-guide.ko.md)의 사용자별
  자격 증명과 `all_projects` 제한이 직접 호출과 똑같이 적용됩니다.
- **실행 전 검사.** 코드를 파싱해 허용 목록 밖의 구문이 있으면 거부합니다. 헬퍼
  모듈은 실제 모듈이 아니라 선별한 객체입니다.
- **제한.** 실제 경과 시간 제한, CPU와 메모리 제한(POSIX만), 호출 횟수 예산,
  출력 상한.

이는 실수로 인한 피해와 도구 출력으로 주입된 코드를 막기 위한 것입니다. 임의의
코드를 실행할 권한이 있는 사람에 대해서는 강화된 경계가 아니므로 신뢰할 수 없는
사용자에게 `openstack_execute`를 노출하지 마세요.
