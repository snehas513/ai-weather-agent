class TransientToolError(Exception):
    pass

class PermanentToolError(Exception):
    pass

class ExecutionTimeoutError(Exception):
    pass

class CircuitOpenError(Exception):
    pass