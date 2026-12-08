# open62541 cell server

The C implementation of the cell from weeks 1 to 3 lives here (CMake project, Dockerfile).
It exposes the same address space as the Python simulator (`Machines/Motor1`, `Machines/Motor2`, variables `Speed`, `SpeedSetpoint`, `Temperature`, `State`, `AlarmMessage`, methods `Start`, `Stop`, `Reset`, `SetSpeed`) so the gateway works against either.

Hard limits and state checks are enforced here too: the gateway's policy is a second line of defence, not the only one.
