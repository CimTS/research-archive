; benchmark generated from python API
(set-info :status unknown)
(declare-fun post_row () (_ BitVec 32))
(assert
 (and (distinct ((_ sign_extend 32) (bvshl post_row (_ bv7 32))) (bvshl ((_ sign_extend 32) post_row) (_ bv7 64))) true))
(check-sat)
