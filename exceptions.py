class TransientToolError(Exception):
    pass

class PermanentToolError(Exception):
    pass

class ExecutionTimeoutError(Exception):
    pass

class CircuitOpenError(Exception):
    pass

class SemanticReviewError(Exception):
    pass

class InvalidToolResultError(Exception):
    pass