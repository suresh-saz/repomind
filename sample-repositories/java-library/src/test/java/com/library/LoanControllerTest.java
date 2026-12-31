package com.library;

import com.library.web.LoanController;
import org.junit.jupiter.api.Test;

class LoanControllerTest {
    @Test
    void borrowsABook() {
        new LoanController().borrow(1L);
    }
}
